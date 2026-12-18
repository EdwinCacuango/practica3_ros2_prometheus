# Consultas PromQL

Verificadas el 18/12/2026 en Prometheus v3.0.1 (`scrape_interval` 5 s) con los tres nodos en funcionamiento normal (publicador a 10 Hz). Las consultas con ventana `[1m]` necesitan al menos un minuto de datos tras arrancar el monitor; con un scrape cada 5 s, la ventana contiene ~12 muestras.

| Objetivo | Consulta | Interpretación |
|---|---|---|
| Disponibilidad | `up{job="ros2_robot"}` | 1 si el último scrape del exportador tuvo éxito, 0 si falló. Mide la disponibilidad del endpoint, no la corrección funcional del robot. Observado: 1. |
| Mensajes acumulados | `ros2_messages_total` | Mensajes recibidos por el monitor desde su arranque, por topic. Vuelve a 0 si el monitor se reinicia: es un dato bruto, no una señal para vigilar. Observado: relación ≈10:1 entre `/cmd_vel` y `/robot/status`. |
| Frecuencia de comandos (1 min) | `rate(ros2_messages_total{topic="/cmd_vel"}[1m])` | Mensajes por segundo recibidos por el monitor en `/cmd_vel` (frecuencia recibida). `rate()` compensa los reinicios del contador. Observado: ≈10,0 msg/s. |
| Velocidad lineal y angular | `{__name__=~"ros2_(linear\|angular)_velocity_.*"}` | Última velocidad solicitada en el momento del scrape (m/s y rad/s); solo valores finitos. Un pico más corto que el intervalo de scrape (5 s) puede no verse. Observado: 0,3 y 0,1. |
| Comandos inválidos (1 min) | `sum(increase(ros2_invalid_commands_total[1m]))` · por motivo: `sum by (reason) (increase(ros2_invalid_commands_total[1m]))` | Comandos inválidos observados en el último minuto. `increase()` extrapola a toda la ventana, así que un único evento aparece como ≈1,09 (1 × 60/55 s). Observado: 0 en reposo; 1,09 en `linear_out_of_range` tras inyectar `linear.x = 2.0`. |
| Batería | `ros2_robot_battery_percent` · ausencia: `absent(ros2_robot_battery_percent)` | Última lectura válida de batería (%). La serie no existe hasta el primer estado válido; `absent()` devuelve 1 en ese caso, lo que distingue "sin datos" de "0 %". Observado: 11,1 % (descarga simulada de 0,1 %/s). |
| Tiempo desde último comando | `time() - ros2_last_message_timestamp_seconds` | Segundos desde el último comando recibido (o desde el arranque del monitor si aún no hubo ninguno). En funcionamiento normal oscila entre 0 y ~5 s en diente de sierra, por el scrape de 5 s. Observado: 0,49 s. |
| Errores | `increase(ros2_robot_errors_total[1m])` | Incrementos de errores del controlador observados por el monitor en el último minuto. La primera muestra es línea base y los reinicios del controlador no restan. Observado: 0 en reposo; 1,09 tras un comando inválido. |
| Percentil 95 del callback | `histogram_quantile(0.95, sum by (le) (rate(ros2_callback_duration_seconds_bucket[1m])))` | Duración (s) por debajo de la cual está el 95 % de los callbacks del último minuto. Es una estimación por interpolación dentro del bucket. Observado: ≈72 µs (acumulado desde el arranque: ≈78 µs). |
| Duración media del callback | `rate(ros2_callback_duration_seconds_sum[1m]) / rate(ros2_callback_duration_seconds_count[1m])` | Duración media exacta (s) del callback en el último minuto, calculada con `_sum` y `_count`. Observado: ≈44 µs (acumulado: ≈47 µs). |

## Percentil 95 frente a media

La media resume el comportamiento típico, pero diluye los casos lentos: si 1 de cada 20 callbacks tardara 5 ms, la media apenas se movería. El p95 indica el valor por debajo del cual está el 95 % de las ejecuciones, así que refleja la cola de la distribución, que es lo relevante para un sistema que debe responder a tiempo. En las pruebas, el p95 (≈72 µs) es ≈1,6 veces la media (≈44 µs), lo que indica una cola hacia valores altos. El p95 es una estimación que depende de los buckets (por eso se ajustaron con datos reales); la media es exacta.

Con `rate(...[1m])` ambas reflejan el último minuto; sin `rate()` acumulan toda la historia desde el arranque y responden con lentitud a los cambios recientes.

## Frecuencia recibida frente a publicada

La frecuencia publicada es la que emite el publicador (10 Hz por su timer). La recibida es la que llega a un suscriptor concreto: `rate(ros2_messages_total{topic="/cmd_vel"}[1m])` mide la recibida por el monitor, y `ros2 topic hz` es otro suscriptor. Pueden diferir si se pierden mensajes (descubrimiento, colas llenas, QoS), si el suscriptor procesa más lento de lo que llegan, si el suscriptor se reinicia (hueco en la serie) o si hay varios publicadores en el mismo topic (la recibida suma todos). En las pruebas se observó una entrega parcial con `ros2 topic pub --once` sin `-w 2` (el mensaje llegó a un suscriptor y no al otro) y 20 Hz con dos publicadores duplicados.

Limitación: solo se mide la frecuencia recibida; compararla con la publicada requeriría instrumentar el publicador.
