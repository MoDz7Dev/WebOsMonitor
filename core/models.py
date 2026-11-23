from django.db import models


class SimulationHistory(models.Model):
    """Historial de simulaciones de CPU y memoria RAM."""

    TIPO_SIMULACION_CHOICES = [
        ('CPU', 'CPU'),
        ('RAM', 'RAM'),
    ]

    tipo_simulacion = models.CharField(
        max_length=10,
        choices=TIPO_SIMULACION_CHOICES,
        verbose_name='Tipo de simulación',
    )
    algoritmo = models.CharField(
        max_length=100,
        verbose_name='Algoritmo',
    )
    parametros_json = models.JSONField(
        default=dict,
        blank=True,
        verbose_name='Parámetros (JSON)',
    )
    resultados_json = models.JSONField(
        default=dict,
        blank=True,
        verbose_name='Resultados (JSON)',
    )
    fecha_creacion = models.DateTimeField(
        auto_now_add=True,
        verbose_name='Fecha de creación',
    )

    class Meta:
        verbose_name = 'Historial de simulación'
        verbose_name_plural = 'Historial de simulaciones'
        ordering = ['-fecha_creacion']

    def __str__(self):
        return f'{self.tipo_simulacion} - {self.algoritmo} - {self.fecha_creacion}'


class BatchAuditLog(models.Model):
    """Registro de auditoría de comandos ejecutados en lotes."""

    ip_cliente = models.GenericIPAddressField(
        verbose_name='IP del cliente',
    )
    comando_ejecutado = models.TextField(
        verbose_name='Comando ejecutado',
    )
    stdout = models.TextField(
        blank=True,
        default='',
        verbose_name='Salida estándar',
    )
    stderr = models.TextField(
        blank=True,
        default='',
        verbose_name='Salida de errores',
    )
    fecha_ejecucion = models.DateTimeField(
        auto_now_add=True,
        verbose_name='Fecha de ejecución',
    )

    class Meta:
        verbose_name = 'Registro de auditoría'
        verbose_name_plural = 'Registros de auditoría'
        ordering = ['-fecha_ejecucion']

    def __str__(self):
        return f'{self.ip_cliente} - {self.comando_ejecutado[:50]} - {self.fecha_ejecucion}'
