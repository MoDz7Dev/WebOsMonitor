"""
Vistas API para los simuladores de WebOS Monitor.

Endpoints:
- POST /api/simulate/cpu/  -> simula planificación de CPU
- POST /api/simulate/ram/  -> simula administración de memoria RAM
"""

import json

from django.http import JsonResponse
from django.views.decorators.csrf import csrf_exempt
from django.views.decorators.http import require_http_methods

from core.models import SimulationHistory, BatchAuditLog
from core.simulators import simulate_cpu, simulate_ram


@csrf_exempt
@require_http_methods(["POST"])
def simulate_cpu_view(request):
    """
    Ejecuta simulación de planificación de CPU.

    Body JSON esperado:
    {
        "algoritmo": "FIFO" | "SJF" | "RR",
        "procesos": [{"nombre": "P1", "TLL": 0, "TRaf": 5}, ...],
        "quantum": 2  # opcional, solo para RR
    }
    """
    try:
        data = json.loads(request.body)
    except (json.JSONDecodeError, ValueError):
        return JsonResponse(
            {'exito': False, 'error': 'Cuerpo JSON inválido'},
            status=400,
        )

    algoritmo = data.get('algoritmo')
    procesos = data.get('procesos', [])
    quantum = data.get('quantum')

    if algoritmo not in ('FIFO', 'SJF', 'RR'):
        return JsonResponse(
            {'exito': False, 'error': "algoritmo debe ser 'FIFO', 'SJF' o 'RR'"},
            status=400,
        )

    if not isinstance(procesos, list) or len(procesos) == 0:
        return JsonResponse(
            {'exito': False, 'error': 'procesos debe ser una lista no vacía'},
            status=400,
        )

    try:
        resultado = simulate_cpu(procesos, algoritmo, quantum)
    except (ValueError, TypeError) as e:
        return JsonResponse({'exito': False, 'error': str(e)}, status=400)

    # Guardar en historial de simulaciones
    SimulationHistory.objects.create(
        tipo_simulacion='CPU',
        algoritmo=algoritmo,
        parametros_json=data,
        resultados_json=resultado,
    )

    return JsonResponse({'exito': True, 'resultado': resultado})


@csrf_exempt
@require_http_methods(["POST"])
def simulate_ram_view(request):
    """
    Ejecuta simulación de administración de memoria RAM.

    Body JSON esperado:
    {
        "M": 100,
        "monitor_size": 10,
        "estrategia": "FIRST_FIT" | "BEST_FIT" | "FIXED",
        "block_size": 10,  # requerido si FIXED
        "operaciones": [
            {"tipo": "asignar", "proceso": "A", "tamaño": 20},
            {"tipo": "liberar", "proceso": "A"},
            {"tipo": "compactar"}
        ]
    }
    """
    try:
        data = json.loads(request.body)
    except (json.JSONDecodeError, ValueError):
        return JsonResponse(
            {'exito': False, 'error': 'Cuerpo JSON inválido'},
            status=400,
        )

    M = data.get('M')
    monitor_size = data.get('monitor_size', 0)
    estrategia = data.get('estrategia')
    block_size = data.get('block_size')
    operaciones = data.get('operaciones', [])

    if not isinstance(M, int) or M <= 0:
        return JsonResponse(
            {'exito': False, 'error': 'M debe ser un entero positivo'},
            status=400,
        )

    if estrategia not in ('FIRST_FIT', 'BEST_FIT', 'FIXED'):
        return JsonResponse(
            {'exito': False, "error": "estrategia debe ser 'FIRST_FIT', 'BEST_FIT' o 'FIXED'"},
            status=400,
        )

    if estrategia == 'FIXED' and (not block_size or block_size <= 0):
        return JsonResponse(
            {'exito': False, 'error': 'block_size es requerido para estrategia FIXED'},
            status=400,
        )

    if not isinstance(operaciones, list):
        return JsonResponse(
            {'exito': False, 'error': 'operaciones debe ser una lista'},
            status=400,
        )

    try:
        resultado = simulate_ram(M, monitor_size, estrategia, block_size, operaciones)
    except (ValueError, TypeError) as e:
        return JsonResponse({'exito': False, 'error': str(e)}, status=400)

    # Guardar en historial de simulaciones
    SimulationHistory.objects.create(
        tipo_simulacion='RAM',
        algoritmo=estrategia,
        parametros_json=data,
        resultados_json=resultado,
    )

    return JsonResponse({'exito': True, 'resultado': resultado})


@csrf_exempt
@require_http_methods(["POST"])
def batch_execute_view(request):
    """
    Ejecuta comandos de diagnóstico en lote (Consola Batch).

    Body JSON esperado:
    {
        "comando": "ls -la /tmp"
    }

    Valida contra lista blanca de comandos seguros y bloquea
    comandos destructivos. Guarda auditoría en BatchAuditLog.
    """
    import shlex
    import subprocess

    try:
        data = json.loads(request.body)
    except (json.JSONDecodeError, ValueError):
        return JsonResponse(
            {'exito': False, 'error': 'Cuerpo JSON inválido'},
            status=400,
        )

    comando = data.get('comando', '').strip()
    if not comando:
        return JsonResponse(
            {'exito': False, 'error': 'comando es requerido'},
            status=400,
        )

    # Lista blanca de comandos seguros de diagnóstico
    COMANDOS_SEGUROS = {
        'ls', 'pwd', 'whoami', 'uname', 'uptime', 'free', 'df',
        'ps', 'ip', 'echo', 'date', 'dir', 'systeminfo',
    }

    # Comandos destructivos bloqueados (lista negra adicional)
    COMANDOS_BLOQUEADOS = {
        'rm', 'shutdown', 'reboot', 'mkfs', 'dd',
        'format', 'del', 'erase', 'fdisk', 'diskpart',
    }

    # Obtener primera palabra del comando (el binario)
    try:
        tokens = shlex.split(comando)
    except ValueError:
        return JsonResponse(
            {'exito': False, 'error': 'Sintaxis de comando inválida'},
            status=400,
        )

    if not tokens:
        return JsonResponse(
            {'exito': False, 'error': 'Comando vacío'},
            status=400,
        )

    binario = tokens[0].lower()

    # Bloquear comandos en lista negra
    if binario in COMANDOS_BLOQUEADOS:
        ip_cliente = _get_client_ip(request)
        BatchAuditLog.objects.create(
            ip_cliente=ip_cliente,
            comando_ejecutado=comando,
            stdout='',
            stderr='Comando bloqueado por política de seguridad',
        )
        return JsonResponse(
            {'exito': False, 'error': f'Comando bloqueado: {binario}'},
            status=403,
        )

    # Validar contra lista blanca
    if binario not in COMANDOS_SEGUROS:
        ip_cliente = _get_client_ip(request)
        BatchAuditLog.objects.create(
            ip_cliente=ip_cliente,
            comando_ejecutado=comando,
            stdout='',
            stderr=f'Comando no permitido: {binario}',
        )
        return JsonResponse(
            {'exito': False, 'error': f'Comando no permitido: {binario}'},
            status=403,
        )

    # Ejecutar comando de forma segura (sin shell para evitar inyección)
    try:
        resultado = subprocess.run(
            tokens,
            capture_output=True,
            text=True,
            timeout=15,
        )
        stdout = resultado.stdout
        stderr = resultado.stderr
    except subprocess.TimeoutExpired:
        stdout = ''
        stderr = 'Comando expiró (timeout > 15s)'
        resultado_returncode = -1
    except FileNotFoundError:
        stdout = ''
        stderr = f'Comando no encontrado: {binario}'
        resultado_returncode = -1
    except Exception as e:
        stdout = ''
        stderr = str(e)
        resultado_returncode = -1
    else:
        resultado_returncode = resultado.returncode

    # Guardar auditoría
    ip_cliente = _get_client_ip(request)
    BatchAuditLog.objects.create(
        ip_cliente=ip_cliente,
        comando_ejecutado=comando,
        stdout=stdout,
        stderr=stderr,
    )

    return JsonResponse({
        'exito': resultado_returncode == 0,
        'stdout': stdout,
        'stderr': stderr,
        'returncode': resultado_returncode,
    })


def _get_client_ip(request):
    """Extrae la IP real del cliente considerando proxies."""
    x_forwarded_for = request.META.get('HTTP_X_FORWARDED_FOR')
    if x_forwarded_for:
        return x_forwarded_for.split(',')[0].strip()
    return request.META.get('REMOTE_ADDR', '0.0.0.0')


@require_http_methods(["GET"])
def index_view(request):
    """Vista principal que sirve la interfaz web de WebOS Monitor."""
    from django.shortcuts import render
    return render(request, 'core/index.html')
