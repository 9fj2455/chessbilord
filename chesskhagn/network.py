import socket
import struct
import threading
import random
import string
import json
import time

BROKER_HOST = "broker.emqx.io"
BROKER_PORT = 1883

class P2PNetwork:
    """
    Kết nối 2 máy tính bất kỳ qua Internet bằng mã phòng 6 ký tự.
    Sử dụng giao thức MQTT 3.1.1 trên socket thuần của Python (không cần cài thêm thư viện).
    """
    def __init__(self):
        self.sock = None
        self.connected = False
        self.room_code = ""
        self.is_host = False
        self.peer_joined = False
        self.status_text = "Chưa kết nối P2P"
        self.incoming_moves = []
        self.incoming_commands = []
        self._stop_event = threading.Event()
        self._lock = threading.Lock()
        self._client_id = "pychess_" + "".join(random.choices(string.ascii_lowercase + string.digits, k=8))

    def generate_room_code(self):
        return "".join(random.choices(string.ascii_uppercase + string.digits, k=6))

    def host_room(self):
        """Tạo mã phòng mới (Chủ phòng cầm Trắng)."""
        self.disconnect()
        self.room_code = self.generate_room_code()
        self.is_host = True
        self.peer_joined = False
        self._connect_broker()
        return self.room_code

    def join_room(self, code):
        """Nhập mã phòng của bạn bè (Người vào cầm Đen)."""
        code = code.strip().upper()
        if not code:
            return False
        self.disconnect()
        self.room_code = code
        self.is_host = False
        self.peer_joined = False
        self._connect_broker()
        return True

    def _encode_remaining_length(self, length):
        encoded = bytearray()
        while True:
            digit = length % 128
            length //= 128
            if length > 0:
                digit |= 0x80
            encoded.append(digit)
            if length == 0:
                break
        return bytes(encoded)

    def _pack_string(self, s):
        b = s.encode("utf-8")
        return struct.pack("!H", len(b)) + b

    def _send_packet(self, packet):
        with self._lock:
            if self.sock:
                try:
                    self.sock.sendall(packet)
                except Exception:
                    self.connected = False

    def _mqtt_connect(self):
        proto = self._pack_string("MQTT")
        flags = 0x02  # Clean session
        keepalive = struct.pack("!H", 30)
        payload = self._pack_string(self._client_id)
        var_header = proto + bytes([4, flags]) + keepalive
        rem_len = self._encode_remaining_length(len(var_header) + len(payload))
        self._send_packet(b"\x10" + rem_len + var_header + payload)

    def _mqtt_subscribe(self, topic):
        pkt_id = struct.pack("!H", 1)
        payload = self._pack_string(topic) + b"\x00"
        var_header = pkt_id
        rem_len = self._encode_remaining_length(len(var_header) + len(payload))
        self._send_packet(b"\x82" + rem_len + var_header + payload)

    def _mqtt_publish(self, topic, message_dict):
        if not self.connected:
            return
        payload_str = json.dumps(message_dict)
        var_header = self._pack_string(topic)
        payload = payload_str.encode("utf-8")
        rem_len = self._encode_remaining_length(len(var_header) + len(payload))
        self._send_packet(b"\x30" + rem_len + var_header + payload)

    def _connect_broker(self):
        self._stop_event.clear()
        self.status_text = f"Đang kết nối phòng {self.room_code}..."
        threading.Thread(target=self._network_loop, daemon=True).start()

    def _network_loop(self):
        topic = f"pychess_p2p_room/{self.room_code}"
        try:
            s = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
            s.settimeout(8.0)
            s.connect((BROKER_HOST, BROKER_PORT))
            s.settimeout(1.0)
            self.sock = s
            self.connected = True

            self._mqtt_connect()
            time.sleep(0.2)
            self._mqtt_subscribe(topic)

            if self.is_host:
                self.status_text = f"Mã phòng: {self.room_code} (Chờ bạn...)"
            else:
                self.status_text = f"Đã vào phòng: {self.room_code}"
                self._mqtt_publish(topic, {"sender": self._client_id, "type": "hello"})

            last_ping = time.time()
            buf = bytearray()

            while not self._stop_event.is_set() and self.connected:
                if time.time() - last_ping > 20:
                    self._send_packet(b"\xc0\x00")  # PINGREQ
                    last_ping = time.time()

                try:
                    data = self.sock.recv(4096)
                    if not data:
                        break
                    buf.extend(data)
                    self._parse_packets(buf)
                except socket.timeout:
                    continue
                except Exception:
                    break
        except Exception as e:
            self.status_text = "Lỗi kết nối mạng P2P!"
            print(f"[P2P Error]: {e}")
        finally:
            self.connected = False

    def _parse_packets(self, buf):
        while len(buf) >= 2:
            pkt_type = buf[0] >> 4
            multiplier = 1
            rem_len = 0
            idx = 1
            while idx < len(buf):
                encoded_byte = buf[idx]
                rem_len += (encoded_byte & 127) * multiplier
                multiplier *= 128
                idx += 1
                if (encoded_byte & 128) == 0:
                    break
            else:
                return  # Chưa nhận đủ header

            total_len = idx + rem_len
            if len(buf) < total_len:
                return  # Chưa nhận đủ gói tin

            body = bytes(buf[idx:total_len])
            del buf[:total_len]

            if pkt_type == 3 and len(body) >= 2:  # PUBLISH
                topic_len = struct.unpack("!H", body[:2])[0]
                msg_bytes = body[2 + topic_len:]
                try:
                    msg = json.loads(msg_bytes.decode("utf-8"))
                    if msg.get("sender") == self._client_id:
                        continue
                    self._handle_message(msg)
                except Exception:
                    pass

    def _handle_message(self, msg):
        mtype = msg.get("type")
        topic = f"pychess_p2p_room/{self.room_code}"
        if mtype == "hello":
            self.peer_joined = True
            self.status_text = f"Phòng {self.room_code}: Đã ghép đôi!"
            self._mqtt_publish(topic, {"sender": self._client_id, "type": "welcome"})
        elif mtype == "welcome":
            self.peer_joined = True
            self.status_text = f"Phòng {self.room_code}: Đã ghép đôi!"
        elif mtype == "move":
            self.incoming_moves.append(msg.get("uci"))
        elif mtype == "reset":
            self.incoming_commands.append("reset")

    def send_move(self, uci_str):
        if self.connected and self.room_code:
            topic = f"pychess_p2p_room/{self.room_code}"
            self._mqtt_publish(topic, {"sender": self._client_id, "type": "move", "uci": uci_str})

    def send_reset(self):
        if self.connected and self.room_code:
            topic = f"pychess_p2p_room/{self.room_code}"
            self._mqtt_publish(topic, {"sender": self._client_id, "type": "reset"})

    def disconnect(self):
        self._stop_event.set()
        self.connected = False
        self.peer_joined = False
        with self._lock:
            if self.sock:
                try:
                    self.sock.close()
                except Exception:
                    pass
                self.sock = None
                self.sock = None

