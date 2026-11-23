"""
Motores algorítmicos para WebOS Monitor.

Implementa simuladores de:
- Planificación de CPU: FIFO, SJF, Round Robin (RR)
- Administración de memoria RAM: First-Fit, Best-Fit, Particiones Fijas, Compactación
"""

import copy


def _init_proc_list(processes):
    """Copia profunda de procesos y añade campos internos de simulación."""
    proc_list = copy.deepcopy(processes)
    for p in proc_list:
        p['remaining'] = p.get('TRaf', 0)
        p['start_time'] = None
        p['finish_time'] = None
    return proc_list


def simulate_cpu(processes, algorithm, quantum=None):
    """
    Simulador de planificación de CPU.

    Parámetros
    ----------
    processes : list[dict]
        Cada proceso: {'nombre': str, 'TLL': int, 'TRaf': int}
    algorithm : str
        'FIFO', 'SJF' o 'RR'
    quantum : int, opcional
        Quantum para Round Robin

    Retorna
    -------
    dict con 'algoritmo', 'gantt', 'procesos', 'TEProm', 'TRProm'
    """
    if not processes:
        return {
            'algoritmo': algorithm,
            'gantt': [],
            'procesos': [],
            'TEProm': 0,
            'TRProm': 0,
        }

    proc_list = _init_proc_list(processes)
    gantt = []

    if algorithm == 'FIFO':
        gantt = _fifo(proc_list)
    elif algorithm == 'SJF':
        gantt = _sjf(proc_list)
    elif algorithm == 'RR':
        q = quantum if quantum and quantum > 0 else 1
        gantt = _round_robin(proc_list, q)
    else:
        raise ValueError(f"Algoritmo no soportado: {algorithm}")

    # Calcular métricas por proceso
    results = []
    total_te = 0
    total_tr = 0
    for p in proc_list:
        te = (p['start_time'] - p['TLL']) if p['start_time'] is not None else 0
        tr = (p['finish_time'] - p['TLL']) if p['finish_time'] is not None else 0
        # En RR preemptivo, TE es más preciso como TR - ráfaga_total
        if algorithm == 'RR':
            te = tr - p.get('TRaf', 0)
        te = max(0, te)
        tr = max(0, tr)
        results.append({
            'nombre': p['nombre'],
            'TLL': p['TLL'],
            'TRaf': p.get('TRaf', 0),
            'inicio': p['start_time'],
            'fin': p['finish_time'],
            'TE': te,
            'TR': tr,
        })
        total_te += te
        total_tr += tr

    n = len(proc_list)
    return {
        'algoritmo': algorithm,
        'gantt': gantt,
        'procesos': results,
        'TEProm': round(total_te / n, 2) if n > 0 else 0,
        'TRProm': round(total_tr / n, 2) if n > 0 else 0,
    }


def _fifo(proc_list):
    """FIFO (FCFS) no expulsivo por orden de llegada."""
    proc_list.sort(key=lambda p: (p['TLL'], p['nombre']))
    current_time = 0
    gantt = []
    for p in proc_list:
        start = max(current_time, p['TLL'])
        finish = start + p['TRaf']
        gantt.append({'proceso': p['nombre'], 'inicio': start, 'fin': finish})
        p['start_time'] = start
        p['finish_time'] = finish
        current_time = finish
    return gantt


def _sjf(proc_list):
    """SJF no expulsivo por menor ráfaga; desempate por FIFO (TLL)."""
    current_time = 0
    remaining = proc_list[:]
    gantt = []
    while remaining:
        arrived = [p for p in remaining if p['TLL'] <= current_time]
        if not arrived:
            # Saltar al próximo tiempo de llegada
            next_arrival = min(p['TLL'] for p in remaining)
            current_time = next_arrival
            continue
        # Menor ráfaga, desempate por TLL y luego nombre
        arrived.sort(key=lambda p: (p['TRaf'], p['TLL'], p['nombre']))
        p = arrived[0]
        remaining.remove(p)
        start = current_time
        finish = start + p['TRaf']
        gantt.append({'proceso': p['nombre'], 'inicio': start, 'fin': finish})
        p['start_time'] = start
        p['finish_time'] = finish
        current_time = finish
    return gantt


def _round_robin(proc_list, quantum):
    """Round Robin expulsivo circular con quantum dado."""
    current_time = 0
    not_arrived = sorted(proc_list, key=lambda p: (p['TLL'], p['nombre']))
    ready_queue = []
    gantt = []

    while not_arrived or ready_queue:
        # Agregar procesos que llegan en este instante
        while not_arrived and not_arrived[0]['TLL'] <= current_time:
            ready_queue.append(not_arrived.pop(0))

        if not ready_queue:
            if not_arrived:
                current_time = not_arrived[0]['TLL']
                continue
            break

        p = ready_queue.pop(0)
        if p['start_time'] is None:
            p['start_time'] = current_time

        run_time = min(quantum, p['remaining'])
        start = current_time
        finish = current_time + run_time
        gantt.append({'proceso': p['nombre'], 'inicio': start, 'fin': finish})
        p['remaining'] -= run_time
        current_time = finish

        # Agregar llegadas durante la ejecución del slice
        while not_arrived and not_arrived[0]['TLL'] <= current_time:
            ready_queue.append(not_arrived.pop(0))

        if p['remaining'] <= 0:
            p['finish_time'] = current_time
        else:
            ready_queue.append(p)

    return gantt


def _merge_free(blocks):
    """Fusiona bloques libres adyacentes en un solo bloque contiguo."""
    if not blocks:
        return blocks
    merged = [blocks[0]]
    for b in blocks[1:]:
        prev = merged[-1]
        if prev['estado'] == 'libre' and b['estado'] == 'libre' and prev['fin'] == b['inicio']:
            merged[-1] = {
                'inicio': prev['inicio'],
                'fin': b['fin'],
                'tamaño': prev['tamaño'] + b['tamaño'],
                'estado': 'libre',
                'proceso': None,
            }
        else:
            merged.append(b)
    return merged


def _metrics(blocks, monitor_size, M):
    """Calcula Mem Avail, Max Avail y detecta fragmentación."""
    free_blocks = [b for b in blocks if b['estado'] == 'libre']
    mem_avail = sum(b['tamaño'] for b in free_blocks)
    max_avail = max((b['tamaño'] for b in free_blocks), default=0)
    fragmentacion = mem_avail > max_avail
    return mem_avail, max_avail, fragmentacion


def simulate_ram(M, monitor_size, strategy, block_size=None, operations=None):
    """
    Simulador de administración de memoria RAM.

    Parámetros
    ----------
    M : int
        Capacidad total de memoria.
    monitor_size : int
        Tamaño reservado del Monitor (inicio de memoria, índice 0).
    strategy : str
        'FIRST_FIT', 'BEST_FIT' o 'FIXED'.
    block_size : int, opcional
        Tamaño de bloque fijo (requerido si strategy='FIXED').
    operations : list[dict], opcional
        Secuencia de operaciones. Cada una puede ser:
        {'tipo': 'asignar', 'proceso': str, 'tamaño': int}
        {'tipo': 'liberar', 'proceso': str}
        {'tipo': 'compactar'}

    Retorna
    -------
    dict con 'estrategia', 'memoria_total', 'monitor_size', 'mem_avail',
    'max_avail', 'fragmentacion', 'mapa_memoria', 'historial'.
    """
    blocks = []
    if monitor_size > 0:
        blocks.append({
            'inicio': 0,
            'fin': monitor_size,
            'tamaño': monitor_size,
            'estado': 'ocupado',
            'proceso': 'Monitor',
        })
    if M > monitor_size:
        blocks.append({
            'inicio': monitor_size,
            'fin': M,
            'tamaño': M - monitor_size,
            'estado': 'libre',
            'proceso': None,
        })

    historial = []

    for op in operations or []:
        tipo = op.get('tipo')

        if tipo == 'asignar':
            pid = op.get('proceso')
            size = int(op.get('tamaño', 0))
            exito, msg = _asignar_bloque(blocks, strategy, block_size, monitor_size, pid, size)
            historial.append({
                'operacion': op,
                'exito': exito,
                'mensaje': msg,
            })

        elif tipo == 'liberar':
            pid = op.get('proceso')
            liberado = False
            for b in blocks:
                if b['estado'] == 'ocupado' and b['proceso'] == pid:
                    b['estado'] = 'libre'
                    b['proceso'] = None
                    liberado = True
            blocks = _merge_free(blocks)
            historial.append({
                'operacion': op,
                'exito': liberado,
                'mensaje': 'Liberado' if liberado else 'Proceso no encontrado',
            })

        elif tipo == 'compactar':
            blocks = _compactar(blocks, monitor_size, M)
            historial.append({
                'operacion': op,
                'exito': True,
                'mensaje': 'Compactación realizada',
            })

        else:
            historial.append({
                'operacion': op,
                'exito': False,
                'mensaje': f'Operación desconocida: {tipo}',
            })

    mem_avail, max_avail, fragmentacion = _metrics(blocks, monitor_size, M)

    return {
        'estrategia': strategy,
        'memoria_total': M,
        'monitor_size': monitor_size,
        'mem_avail': mem_avail,
        'max_avail': max_avail,
        'fragmentacion': fragmentacion,
        'mapa_memoria': blocks,
        'historial': historial,
    }


def _asignar_bloque(blocks, strategy, block_size, monitor_size, pid, size):
    """
    Intenta asignar un bloque de 'size' para 'pid' según la estrategia.
    Retorna (exito, mensaje).
    """
    if strategy == 'FIXED':
        return _asignar_fixed(blocks, block_size, monitor_size, pid, size)

    candidates = [
        b for b in blocks
        if b['estado'] == 'libre' and b['tamaño'] >= size
    ]
    if not candidates:
        return False, 'Espacio insuficiente'

    if strategy == 'FIRST_FIT':
        selected = candidates[0]
    elif strategy == 'BEST_FIT':
        selected = min(candidates, key=lambda b: b['tamaño'])
    else:
        return False, f'Estrategia desconocida: {strategy}'

    idx = blocks.index(selected)
    restante = selected['tamaño'] - size
    nuevo = {
        'inicio': selected['inicio'],
        'fin': selected['inicio'] + size,
        'tamaño': size,
        'estado': 'ocupado',
        'proceso': pid,
    }
    blocks[idx:idx + 1] = [nuevo]
    if restante > 0:
        blocks.insert(idx + 1, {
            'inicio': selected['inicio'] + size,
            'fin': selected['fin'],
            'tamaño': restante,
            'estado': 'libre',
            'proceso': None,
        })
    return True, 'Asignado'


def _asignar_fixed(blocks, block_size, monitor_size, pid, size):
    """
    Particiones fijas con vector binario V[] (0=libre, 1=ocupado).
    La memoria usable comienza después del Monitor.
    """
    if not block_size or block_size <= 0:
        return False, 'block_size requerido para FIXED'

    usable_start = monitor_size
    usable_size = sum(
        b['tamaño'] for b in blocks if b['estado'] == 'libre'
    )
    total_blocks = usable_size // block_size

    v = []
    for b in blocks:
        if b['estado'] == 'libre':
            n_sub = b['tamaño'] // block_size
            v.extend([0] * n_sub)
        else:
            n_sub = b['tamaño'] // block_size
            v.extend([1] * n_sub)

    needed = (size + block_size - 1) // block_size

    start_idx = -1
    for i in range(len(v) - needed + 1):
        if all(v[i + k] == 0 for k in range(needed)):
            start_idx = i
            break

    if start_idx == -1:
        return False, 'Espacio insuficiente en particiones fijas'

    for k in range(needed):
        v[start_idx + k] = 1

    new_blocks = []
    offset = usable_start
    i = 0
    while i < len(v):
        if v[i] == 1:
            j = i
            while j < len(v) and v[j] == 1:
                j += 1
            count = j - i
            new_blocks.append({
                'inicio': offset,
                'fin': offset + count * block_size,
                'tamaño': count * block_size,
                'estado': 'ocupado',
                'proceso': pid,
            })
            offset += count * block_size
            i = j
        else:
            j = i
            while j < len(v) and v[j] == 0:
                j += 1
            count = j - i
            new_blocks.append({
                'inicio': offset,
                'fin': offset + count * block_size,
                'tamaño': count * block_size,
                'estado': 'libre',
                'proceso': None,
            })
            offset += count * block_size
            i = j

    monitor_blocks = [b for b in blocks if b['estado'] == 'ocupado' and b.get('proceso') == 'Monitor']
    blocks.clear()
    blocks.extend(monitor_blocks)
    blocks.extend(new_blocks)
    blocks = _merge_free(blocks)
    return True, 'Asignado en partición fija'


def _compactar(blocks, monitor_size, M):
    """
    Compactación: reubica procesos activos contiguos después del Monitor
    y unifica todo el espacio libre al final.
    """
    occupied = [b for b in blocks if b['estado'] == 'ocupado' and b.get('proceso') != 'Monitor']
    occupied.sort(key=lambda b: b['inicio'])

    new_blocks = []
    if monitor_size > 0:
        new_blocks.append({
            'inicio': 0,
            'fin': monitor_size,
            'tamaño': monitor_size,
            'estado': 'ocupado',
            'proceso': 'Monitor',
        })

    current = monitor_size
    for b in occupied:
        new_blocks.append({
            'inicio': current,
            'fin': current + b['tamaño'],
            'tamaño': b['tamaño'],
            'estado': 'ocupado',
            'proceso': b['proceso'],
        })
        current += b['tamaño']

    if current < M:
        new_blocks.append({
            'inicio': current,
            'fin': M,
            'tamaño': M - current,
            'estado': 'libre',
            'proceso': None,
        })

    return new_blocks