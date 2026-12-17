"""Small paho-mqtt (v2 API) helper shared by M01, M02 and the benchmark."""

import socket
import threading

import paho.mqtt.client as mqtt

QOS = 1

TOPIC_CMD = "kkd/m01/cmd"      # M01 -> M02 commands
TOPIC_ACK = "kkd/m02/ack"      # M02 -> M01 command acknowledgements
TOPIC_BENCH = "kkd/bench"      # benchmark probe (sent by bench-tx, emulating M01) -> M02
TOPIC_BENCH_ACK = "kkd/bench/ack"


def connect(settings, client_id, topics, on_message, wait=None):
    """Start a client that (re)subscribes to `topics` on every (re)connect.

    Connects asynchronously, so it also works while the broker is still starting.
    If `wait` (seconds) is given, block until connected and subscribed, or raise
    TimeoutError. Subscriptions are sent before anything published afterwards.
    """
    client = mqtt.Client(mqtt.CallbackAPIVersion.VERSION2, client_id=client_id)
    ready = threading.Event()

    def on_connect(cl, userdata, flags, reason_code, properties):
        if reason_code.is_failure:
            print("%s: MQTT connect failed: %s" % (client_id, reason_code), flush=True)
            return
        # Without TCP_NODELAY, Nagle + delayed ACK add a constant ~40-50 ms to small
        # QoS 1 messages (a PUBACK is still unacknowledged when the next PUBLISH is written).
        cl.socket().setsockopt(socket.IPPROTO_TCP, socket.TCP_NODELAY, 1)
        for topic in topics:
            cl.subscribe(topic, qos=QOS)
        ready.set()

    client.on_connect = on_connect
    client.on_message = on_message
    client.reconnect_delay_set(min_delay=1, max_delay=5)
    client.connect_async(settings.mqtt_host, settings.mqtt_port, keepalive=30)
    client.loop_start()
    if wait is not None and not ready.wait(wait):
        client.loop_stop()
        raise TimeoutError("MQTT broker %s:%d not reachable" % (settings.mqtt_host, settings.mqtt_port))
    return client
