# Práctica: Monitorización de ROS 2 con Prometheus

**Asignatura:** DevSecOps en Sistemas Autónomos · **Bloque:** Shift Right y observabilidad · **Duración orientativa:** 2–3 horas (más ampliaciones) · **Nivel:** básico-intermedio.

## 1. Contexto y objetivos

Instrumentar una aplicación robótica simulada para observar su comportamiento, detectar anomalías y utilizar evidencias operacionales para mejorar el desarrollo. No se requiere robot físico ni Gazebo. Al finalizar deberás distinguir métricas, logs y alertas; utilizar Counter, Gauge e Histogram; configurar Prometheus, consultar PromQL, visualizar con Grafana y cerrar el ciclo Shift Right–Shift Left mediante una prueba de regresión.

## 2. Arquitectura

```mermaid
flowchart LR
 P[Command Publisher] -->|/cmd_vel| C[Robot Controller]
 P -->|/cmd_vel| M[Robot Monitor]
 C -->|/robot/status| M
 M -->|HTTP /metrics| S[Prometheus]
 S --> G[Grafana]
 S --> A[Alertas]
 A --> F[Feedback al desarrollo]
```

Prometheus recoge métricas mediante HTTP; no se suscribe directamente a topics ROS 2. El controlador valida comandos, no mueve un robot. El publicador genera comandos a 10 Hz. El controlador acepta velocidades lineales de ±1 m/s y angulares de ±2 rad/s, rechaza valores no finitos y publica estado JSON con batería y errores a 1 Hz.

## 3. Repositorio y tareas

- `src/ros2_observability`: paquete ROS 2 compilable con publicador y controlador proporcionados y monitor parcialmente implementado.
- `monitoring/`: Docker Compose y configuración inicial de Prometheus; reglas pendientes.
- `docs/consultas.md`: plantilla de consultas.
- `evidencias/`: plantilla de resultados experimentales.
- `src/ros2_observability/test/`: espacio para la prueba de regresión.
- `.github/workflows/`: instrucciones para integración continua.

Los TODO 1–7 indican el trabajo pendiente. No se proporciona el dashboard ni las reglas resueltas.

## 4. Preparación y ejecución inicial

Requisitos: Ubuntu 24.04, ROS 2 Jazzy, Python 3, colcon, Docker Engine y plugin Docker Compose. Ejecutar desde una máquina Linux de laboratorio. Comprobar que los puertos 8000, 9090 y 3000 están libres. Utilizar un ROS_DOMAIN_ID aislado, acordado con el docente, en todas las terminales; no conectar a robots físicos.

```bash
sudo apt update
sudo apt install python3-prometheus-client python3-colcon-common-extensions python3-pytest
source /opt/ros/jazzy/setup.bash
# Desde la raíz del repositorio:
colcon build --symlink-install
source install/setup.bash
```

En tres terminales, desde la raíz, cargar `source /opt/ros/jazzy/setup.bash` y `source install/setup.bash` y ejecutar respectivamente:

```bash
ros2 run ros2_observability command_publisher
ros2 run ros2_observability robot_controller
ros2 run ros2_observability robot_monitor
```

Comprobar con `ros2 topic list`, `ros2 topic hz /cmd_vel` y `curl http://127.0.0.1:8000/metrics`. Inicialmente solo se expone el contador de mensajes, además de métricas internas de la biblioteca. El resto es trabajo del alumno.

En otra terminal, desde la raíz:

```bash
cd monitoring
docker compose up -d
docker compose ps
```

Abrir Prometheus en http://localhost:9090 y comprobar Targets. Grafana está en http://localhost:3000 (credenciales iniciales admin/admin; cambiar contraseña). Configurar fuente de datos Prometheus con http://127.0.0.1:9090. La red host simplifica el laboratorio Linux; los servicios escuchan solo en loopback. Las imágenes están fijadas para reproducibilidad, no certificadas como actualizadas o seguras.

## 5. Tarea A — Instrumentación (TODO 1–4)

Completar `robot_monitor.py` utilizando prometheus_client.

| Métrica | Tipo | Significado |
|---|---|---|
| ros2_messages_total | Counter | Mensajes recibidos por topic (proporcionada) |
| ros2_linear_velocity_mps | Gauge | Última velocidad lineal solicitada |
| ros2_angular_velocity_radps | Gauge | Última velocidad angular solicitada |
| ros2_invalid_commands_total | Counter | Comandos inválidos observados |
| ros2_last_message_timestamp_seconds | Gauge | Tiempo Unix del último comando |
| ros2_callback_duration_seconds | Histogram | Duración del callback de comandos |
| ros2_robot_battery_percent | Gauge | Batería simulada |
| ros2_robot_errors_total | Counter | Incrementos de errores del controlador observados |
| up | Gauge | Disponibilidad del endpoint (generada por Prometheus) |

Reutilizar los límites del controlador. Gestionar valores no finitos, JSON malformado y reinicios del controlador sin incrementar negativamente un Counter. Documentar cómo se trata la primera muestra de errores y el estado antes de recibir mensajes o batería. Evitar alertas de batería falsa al inicio y distinguir ausencia de datos de cero. Utilizar etiquetas de cardinalidad limitada. Medir duración de procesamiento, no confundirla con latencia extremo a extremo. Elegir buckets apropiados y justificar su resolución.

**Aceptación:** endpoint accesible, métricas coherentes con los topics y sin excepciones ante entradas malformadas. Explicar por qué batería no debe ser un Counter.

## 6. Tarea B — PromQL

Completar `docs/consultas.md` y verificar cada consulta en Prometheus. Utilizar rate, increase, time e histogram_quantile donde corresponda. Esperar al menos un minuto para estabilizar las consultas con ventanas temporales. Explicar el percentil 95 frente a la media, y la diferencia entre frecuencia recibida y publicada.

## 7. Tarea C — Dashboard Grafana

Crear `ROS 2 – Runtime Security and Observability`, actualización cada 5 s, con nueve paneles: disponibilidad (Stat), frecuencia de comandos, velocidad lineal, velocidad angular, comandos inválidos, batería (Gauge), duración p95, tiempo desde último comando (Stat) y errores. Usar unidades y títulos claros. Exportar a `monitoring/dashboard.json` y comprobar que puede importarse seleccionando la fuente de datos correcta.

## 8. Tarea D — Alertas (TODO 5)

Completar `monitoring/alert_rules.yml` con las siguientes condiciones. No se proporcionan las expresiones PromQL.

| Nombre | Condición | Persistencia | Severidad |
|---|---|---|---|
| ROS2ExporterDown | Endpoint no disponible | 15 s | critical |
| InvalidRobotCommands | Incremento de inválidos en 1 min > 0 | inmediata | warning |
| RobotCommunicationLost | Más de 5 s sin comandos | 10 s | critical |
| RobotBatteryLow | Batería < 20 % tras recibir estado válido | 10 s | warning |
| HighCommandFrequency | Frecuencia media en 1 min > 30 Hz | 10 s | warning |

Añadir anotaciones descriptivas. Considerar el arranque y la ausencia de métricas. Validar desde `monitoring/`:

```bash
docker compose exec prometheus promtool check config /etc/prometheus/prometheus.yml
docker compose exec prometheus promtool check rules /etc/prometheus/alert_rules.yml
docker compose restart prometheus
```

En Alerts distinguir Inactive, Pending y Firing. No se requiere Alertmanager: las alertas se observan en Prometheus, no se envían notificaciones. El tiempo de detección depende del scraping, evaluación, ventana y persistencia.

## 9. Tarea E — Experimentos controlados

Realizar únicamente sobre el sistema simulado. Registrar resultados en `evidencias/README.md`, incluyendo capturas y tiempos. Restaurar el estado normal entre experimentos y esperar a que las ventanas temporales dejen de contener muestras anómalas. No detener el controlador salvo cuando se indique.

### E1. Funcionamiento normal
Mantener todos los nodos durante dos minutos. Registrar frecuencia cercana a 10 Hz, velocidades, batería, disponibilidad y ausencia de alertas inesperadas. Establecer una línea base.

### E2. Comando inválido
```bash
ros2 topic pub --once /cmd_vel geometry_msgs/msg/Twist '{linear: {x: 2.0}, angular: {z: 0.0}}'
```
Esperar rechazo del controlador, incremento del contador y alerta InvalidRobotCommands. ¿Puede distinguirse un error de programación de una acción maliciosa solo con esta métrica?

### E3. Pérdida de comandos
Detener el publicador con Ctrl+C. Mantener controlador y monitor. Observar el tiempo desde el último comando y RobotCommunicationLost. ¿Por qué up puede seguir siendo 1? Reiniciar el publicador al terminar.

### E4. Frecuencia anómala
Detener el publicador normal y ejecutar durante al menos 90 s:
```bash
ros2 topic pub -r 50 /cmd_vel geometry_msgs/msg/Twist '{linear: {x: 0.2}, angular: {z: 0.0}}'
```
Observar HighCommandFrequency, frecuencia efectiva y duración del callback. ¿Implica necesariamente un incidente? Detener el publicador de prueba y restaurar el normal.

### E5. Caída del exportador
Detener robot_monitor. Observar up y ROS2ExporterDown. Reiniciar el monitor y comprobar recuperación. ¿Qué ocurre con los contadores al reiniciar?

### E6. Batería baja
Detener el controlador y reiniciarlo con:
```bash
ros2 run ros2_observability robot_controller --ros-args -p initial_battery:=19.0
```
Observar RobotBatteryLow. Restaurar el controlador con batería inicial normal. Analizar posibles efectos del reinicio en los contadores.

## 10. Tarea F — Del Shift Right al Shift Left (TODO 6–7)

Seleccionar una anomalía y crear una prueba automatizada de regresión que permita detectarla antes del despliegue. Por ejemplo: validación de comandos, pérdida de comunicación, carga, rendimiento, disponibilidad o datos de estado. Documentar el requisito, el fallo, la prueba, cómo ejecutarla y su resultado. Explicar cómo integrarla en GitHub Actions (dependencias, comando, criterio de fallo y evidencias). Implementar el workflow es una ampliación opcional.

## 11. Ampliaciones opcionales

Node Exporter (recursos del sistema), cAdvisor (contenedores), Alertmanager (notificaciones), Loki (logs), ros2_tracing (trazas), diagnostic_msgs (diagnósticos), SROS2 (seguridad DDS), promtool test rules (pruebas de alertas) y GitHub Actions (CI).

## 12. Entrega

Repositorio Git con paquete ROS 2, configuración Compose y Prometheus, reglas, dashboard JSON, consultas, evidencias de los seis experimentos, prueba automatizada, instrucciones reproducibles e informe breve de conclusiones. No incluir contraseñas ni datos sensibles. Identificar limitaciones y resultados no alcanzados. Completar las preguntas de `docs/preguntas.md` individualmente.

## 13. Rúbrica

| Criterio | Peso |
|---|---:|
| Funcionamiento ROS 2 | 15 % |
| Instrumentación | 20 % |
| Prometheus | 15 % |
| Grafana | 10 % |
| Alertas | 15 % |
| Experimentación | 10 % |
| Shift Right–Shift Left | 10 % |
| Documentación | 5 % |
| Total | 100 % |

## 14. Seguridad y limitaciones

Una anomalía no prueba un ataque. Disponibilidad no equivale a corrección funcional. Prometheus no sustituye un IDS, ni garantiza integridad de evidencias, ni previene incidentes. No utilizarlo como parada de emergencia o seguridad funcional en tiempo real. Los umbrales son didácticos. El endpoint no incorpora autenticación; mantenerlo local. No publicar los servicios en Internet.

## 15. Finalización y limpieza

Detener nodos con Ctrl+C. Desde monitoring ejecutar `docker compose down` (conserva datos). Solo si deseas borrar las métricas y dashboards locales, ejecutar `docker compose down -v` después de exportar evidencias.

## 16. Referencias

- ROS 2 Jazzy: https://docs.ros.org/en/jazzy/
- Prometheus: https://prometheus.io/docs/prometheus/latest/getting_started/
- Tipos de métricas: https://prometheus.io/docs/concepts/metric_types/
- Alertas: https://prometheus.io/docs/prometheus/latest/configuration/alerting_rules/
- Cliente Python: https://prometheus.github.io/client_python/
- Grafana: https://grafana.com/docs/grafana/latest/
