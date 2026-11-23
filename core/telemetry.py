"""
Módulo de telemetría en tiempo real para WebOS Monitor.

Extrae métricas del sistema usando psutil, con lectura directa de
/proc/meminfo y /proc/stat cuando se ejecuta en Linux, y manejo
seguro (fallback) cuando se prueba en Windows.
"""

import platform
from datetime import datetime

import psutil


def _read_proc_meminfo():
    """Lee /proc/meminfo en Linux y devuelve claves normalizadas en kB."""
    if platform.system() != 'Linux':
        return {}
    try:
        info = {}
        with open('/proc/meminfo', 'r', encoding='utf-8') as f:
            for line in f:
                if ':' in line:
                    key, val = line.split(':', 1)
                    info[key.strip()] = val.strip()
        return info
    except (IOError, OSError, UnicodeDecodeError):
        return {}


def _read_proc_stat_cpu():
    """Lee /proc/stat en Linux y devuelve tiempos de CPU en jiffies."""
    if platform.system() != 'Linux':
        return None
    try:
        with open('/proc/stat', 'r', encoding='utf-8') as f:
            first_line = f.readline()
        if first_line.startswith('cpu '):
            return [int(x) for x in first_line.split()[1:]]
    except (IOError, OSError, ValueError, UnicodeDecodeError):
        return None
    return None


def get_cpu_telemetry():
    """Devuelve uso de CPU total y por núcleo."""
    try:
        per_cpu = psutil.cpu_percent(interval=None, percpu=True)
        total_cpu = psutil.cpu_percent(interval=None)
        return {
            'total': round(float(total_cpu), 2),
            'per_core': [round(float(p), 2) for p in per_cpu],
            'count': psutil.cpu_count(logical=True) or 0,
        }
    except Exception:
        return {'total': 0.0, 'per_core': [], 'count': 0}


def get_memory_telemetry():
    """Devuelve información de memoria RAM en MB y porcentaje."""
    try:
        vm = psutil.virtual_memory()
        total_mb = round(vm.total / (1024 * 1024), 2)
        available_mb = round(vm.available / (1024 * 1024), 2)
        used_mb = round(vm.used / (1024 * 1024), 2)
        free_mb = round(vm.free / (1024 * 1024), 2)
        cached_mb = round(getattr(vm, 'cached', 0) / (1024 * 1024), 2)
        percent = round(float(vm.percent), 2)

        meminfo = _read_proc_meminfo()
        if meminfo:
            def _kb(key, default=0):
                try:
                    raw = meminfo.get(key, f'{default} kB')
                    return int(str(raw).split()[0])
                except (ValueError, AttributeError):
                    return default

            mem_total_kb = _kb('MemTotal', 0)
            mem_available_kb = _kb('MemAvailable', 0)
            mem_free_kb = _kb('MemFree', 0)
            buffers_kb = _kb('Buffers', 0)
            cached_kb = _kb('Cached', 0)

            if mem_total_kb > 0:
                total_mb = round(mem_total_kb / 1024, 2)
                available_mb = round(mem_available_kb / 1024, 2)
                free_mb = round(mem_free_kb / 1024, 2)
                cached_mb = round((cached_kb + buffers_kb) / 1024, 2)
                used_mb = round((mem_total_kb - mem_available_kb) / 1024, 2)
                percent = round((mem_total_kb - mem_available_kb) / mem_total_kb * 100, 2)

        return {
            'total_mb': total_mb,
            'available_mb': available_mb,
            'used_mb': used_mb,
            'free_mb': free_mb,
            'cached_mb': cached_mb,
            'percent': percent,
        }
    except Exception:
        return {
            'total_mb': 0.0,
            'available_mb': 0.0,
            'used_mb': 0.0,
            'free_mb': 0.0,
            'cached_mb': 0.0,
            'percent': 0.0,
        }


def get_network_telemetry():
    """Devuelve contadores de tráfico de red acumulados."""
    try:
        net = psutil.net_io_counters()
        return {
            'bytes_sent': int(net.bytes_sent),
            'bytes_recv': int(net.bytes_recv),
            'packets_sent': int(net.packets_sent),
            'packets_recv': int(net.packets_recv),
        }
    except Exception:
        return {
            'bytes_sent': 0,
            'bytes_recv': 0,
            'packets_sent': 0,
            'packets_recv': 0,
        }


def get_processes_telemetry():
    """Devuelve top 15 de procesos ordenados por uso de CPU con sus PCB."""
    try:
        processes = []
        for proc in psutil.process_iter(
            ['pid', 'ppid', 'name', 'username', 'status', 'cpu_percent', 'memory_percent']
        ):
            try:
                pinfo = proc.info
                processes.append({
                    'pid': pinfo.get('pid'),
                    'ppid': pinfo.get('ppid'),
                    'name': pinfo.get('name') or 'unknown',
                    'user': pinfo.get('username') or 'unknown',
                    'status': pinfo.get('status') or 'unknown',
                    'cpu_percent': round(float(pinfo.get('cpu_percent') or 0), 2),
                    'memory_percent': round(float(pinfo.get('memory_percent') or 0), 2),
                })
            except (psutil.NoSuchProcess, psutil.AccessDenied, psutil.ZombieProcess):
                continue

        processes.sort(key=lambda x: x['cpu_percent'], reverse=True)
        top_cpu = processes[:15]

        return {
            'top_cpu': top_cpu,
            'count': len(processes),
        }
    except Exception:
        return {'top_cpu': [], 'count': 0}


def get_full_telemetry():
    """Devuelve todo el conjunto de telemetría en un diccionario."""
    return {
        'timestamp': datetime.now().isoformat(),
        'platform': platform.system(),
        'cpu': get_cpu_telemetry(),
        'memory': get_memory_telemetry(),
        'network': get_network_telemetry(),
        'processes': get_processes_telemetry(),
    }