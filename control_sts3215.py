#!/usr/bin/env python3
"""
Feetech STS3215 键盘控制程序
=============================
控制方式：
  ↑/↓      — 按住旋转方向（累加位置增量）
  ←/→      — 调节运动速度
  h / H    — 回到中位 (2048)
  r / R    — 从舵机重新读取当前位置
  SPACE    — 急停（目标位置锁定为当前位置）
  ESC / q  — 退出

硬件连接：
  支持 Waveshare 串行总线舵机驱动板 或 USB-TTL 转换器。
  舵机通讯参数：1000000 bps, 8N1, SCS Protocol 0

安装依赖：
  pip install pyserial

接线：
  STS3215  -> 驱动板/转换器
  红线(VCC) -> 12V 电源正极
  绿线(DATA) -> TX/RX (半双工)
  黄线(DATA) -> (同上，通常绿黄短接)
  棕线(GND) -> 电源负极 / 转换器 GND

  对于 Waveshare 驱动板：将舵机 4P 线插入 SERVO 口，
  USB-C 连接电脑，12V 电源供电。
"""

import curses
import sys
import time

import serial

# ── SCS 协议常量 ───────────────────────────────────────────────
BROADCAST_ID = 0xFE

INST_PING = 0x01
INST_READ = 0x02
INST_WRITE = 0x03
INST_REG_WRITE = 0x04
INST_ACTION = 0x05
INST_SYNC_WRITE = 0x83

# ── STS3215 控制表地址 (Protocol 0) ────────────────────────────
ADDR_TORQUE_ENABLE = 40
ADDR_GOAL_POSITION = 42
ADDR_GOAL_VELOCITY = 46
ADDR_PRESENT_POSITION = 56
ADDR_PRESENT_VELOCITY = 58
ADDR_PRESENT_LOAD = 60
ADDR_OPERATING_MODE = 33
ADDR_LOCK = 55

RESOLUTION = 4096  # STS3215 一圈 4096 步
MAX_SPEED = 3073   # 速度寄存器最大值（再大舵机也跑不更快）
LOAD_STOP_THRESHOLD = 700  # 负载 > 70% 自动急停（1023=堵转）
# 物理极限: 45 RPM / 0.222 sec/60° @12V
# 换算: 3073 steps/s ≈ 45 RPM

MODE_POSITION = 0   # 位置模式（有限角度）
MODE_WHEEL = 1      # 车轮模式（无限旋转）


def _sign_magnitude_encode(value: int, sign_bit: int = 15) -> int:
    """
    STS3215 使用 15-bit sign-magnitude 编码。
    对于位置模式 (0~4095)，直接返回原值（sign bit 为 0）。
    """
    max_mag = (1 << sign_bit) - 1
    mag = abs(value)
    if mag > max_mag:
        mag = max_mag  # clamp 而非报错
    direction = 1 if value < 0 else 0
    return (direction << sign_bit) | mag


def _checksum(packet: list[int]) -> int:
    """SCS 协议校验和：~(ID + LENGTH + 参数...) & 0xFF"""
    ck = sum(packet[2:]) & 0xFF  # 从 ID 开始，到最后一个参数
    return (~ck) & 0xFF


# ── STS3215 驱动程序 ──────────────────────────────────────────

class STS3215:
    """通过 SCS Protocol 0 控制 STS3215 舵机。"""

    def __init__(self, port: str, servo_id: int = 1, baudrate: int = 1_000_000):
        self.servo_id = servo_id
        self.ser = serial.Serial(
            port=port,
            baudrate=baudrate,
            bytesize=serial.EIGHTBITS,
            parity=serial.PARITY_NONE,
            stopbits=serial.STOPBITS_ONE,
            timeout=0.02,          # 20ms 读超时
            write_timeout=0.02,
        )
        # 半双工：关闭 RS485 方向控制（用不到，驱动板自动处理）
        time.sleep(0.1)  # 等待端口稳定

    # ── 底层协议 ──────────────────────────────────────────────

    def _tx(self, packet: list[int]) -> None:
        """发送报文（无等待）。"""
        self.ser.write(bytes(packet))

    def _txrx(self, tx_packet: list[int], rx_data_len: int) -> bytes | None:
        self.ser.reset_input_buffer()
        self._tx(tx_packet)

        resp = self.ser.read(4 + rx_data_len + 4)

        if len(resp) < 5:
            return None
        if resp[0] != 0xFF or resp[1] != 0xFF:
            return None

        length = resp[3]
        expected = 4 + length
        if len(resp) < expected:
            resp += self.ser.read(expected - len(resp))
        if len(resp) < expected:
            return None

        # SCS checksum: ~(ID + LEN + ERROR + DATA...) & 0xFF
        ck_calc = (~sum(resp[2:-1]) & 0xFF)
        if resp[-1] != ck_calc:
            return None

        return resp[5:-1]

    # ── 高层 API ─────────────────────────────────────────────

    def write1(self, addr: int, value: int) -> None:
        """写 1 字节到寄存器。"""
        pkt = [0xFF, 0xFF, self.servo_id, 4, INST_WRITE, addr, value & 0xFF]
        pkt.append(_checksum(pkt))
        self._tx(pkt)
        time.sleep(0.001)

    def write2(self, addr: int, value: int) -> None:
        """写 2 字节到寄存器 (低位优先)。"""
        lo = value & 0xFF
        hi = (value >> 8) & 0xFF
        pkt = [0xFF, 0xFF, self.servo_id, 5, INST_WRITE, addr, lo, hi]
        pkt.append(_checksum(pkt))
        self._tx(pkt)
        time.sleep(0.001)

    def read1(self, addr: int) -> int | None:
        """读 1 字节寄存器。"""
        pkt = [0xFF, 0xFF, self.servo_id, 4, INST_READ, addr, 1]
        pkt.append(_checksum(pkt))
        data = self._txrx(pkt, 1)
        if data is None or len(data) < 1:
            return None
        return data[0]

    def read2(self, addr: int) -> int | None:
        """读 2 字节寄存器 (低位优先)。"""
        pkt = [0xFF, 0xFF, self.servo_id, 4, INST_READ, addr, 2]
        pkt.append(_checksum(pkt))
        data = self._txrx(pkt, 2)
        if data is None or len(data) < 2:
            return None
        return data[0] | (data[1] << 8)

    # ── 功能函数 ─────────────────────────────────────────────

    def enable_torque(self) -> None:
        """使能力矩输出并锁定 EEPROM。"""
        self.write1(ADDR_TORQUE_ENABLE, 1)
        self.write1(ADDR_LOCK, 1)

    def disable_torque(self) -> None:
        """关闭力矩输出并解锁 EEPROM。"""
        self.write1(ADDR_LOCK, 0)
        self.write1(ADDR_TORQUE_ENABLE, 0)

    def set_operating_mode(self, mode: int) -> None:
        """
        切换操作模式。
        mode=0: 位置模式（有限角度）
        mode=1: 车轮模式（无限旋转）
        """
        self.disable_torque()
        time.sleep(0.02)
        self.write1(ADDR_OPERATING_MODE, mode)
        time.sleep(0.02)
        self.enable_torque()

    def set_goal_position(self, pos: int) -> None:
        """设置目标位置 (0 ~ 4095)。仅位置模式有效。"""
        pos = max(0, min(RESOLUTION - 1, int(pos)))
        self.write2(ADDR_GOAL_POSITION, pos)

    def set_goal_velocity(self, speed: int) -> None:
        """
        位置模式下设置最大速度 (0 ~ MAX_SPEED)。
        值越大运动越快。0 = 使用默认速度。
        """
        speed = max(0, min(MAX_SPEED, int(speed)))
        self.write2(ADDR_GOAL_VELOCITY, speed)

    def set_wheel_speed(self, speed: int) -> None:
        """
        车轮模式下设置旋转速度。
        正负号控制方向，绝对值控制快慢。
        """
        speed = max(-MAX_SPEED, min(MAX_SPEED, int(speed)))
        encoded = _sign_magnitude_encode(speed, 15)
        self.write2(ADDR_GOAL_VELOCITY, encoded)

    def read_position(self) -> int | None:
        """读取当前实际位置 (0~4095)。"""
        return self.read2(ADDR_PRESENT_POSITION)

    def read_velocity(self) -> int | None:
        raw = self.read2(ADDR_PRESENT_VELOCITY)
        if raw is None:
            return None
        direction = (raw >> 15) & 1
        magnitude = raw & 0x7FFF
        return -magnitude if direction else magnitude

    def read_load(self) -> int | None:
        """
        读取当前负载 (-1023 ~ +1023)。
        10-bit sign-magnitude，接近 ±1023 表示堵转。
        """
        raw = self.read2(ADDR_PRESENT_LOAD)
        if raw is None:
            return None
        direction = (raw >> 10) & 1
        magnitude = raw & 0x3FF
        return -magnitude if direction else magnitude

    def emergency_stop(self) -> None:
        self.write2(ADDR_GOAL_VELOCITY, 0)
        self.write1(ADDR_TORQUE_ENABLE, 0)
        time.sleep(0.02)
        self.write1(ADDR_TORQUE_ENABLE, 1)
        self.write2(ADDR_GOAL_VELOCITY, 0)

    def set_acceleration(self, accel: int) -> None:
        """设置加速度 (0~254)。值越大加减速越陡。"""
        accel = max(0, min(254, int(accel)))
        self.write1(41, accel)

    def close(self) -> None:
        """清理：关闭力矩、关闭串口。"""
        try:
            self.disable_torque()
        except Exception:
            pass
        self.ser.close()


# ── curses UI ────────────────────────────────────────────────

def draw_ui(stdscr, servo, pos, target_or_speed, speed, pos_step, mode, load):
    stdscr.clear()
    h, w = stdscr.getmaxyx()

    title = "POSITION" if mode == MODE_POSITION else "WHEEL"
    over = " 🔴 OVERLOAD" if abs(load) > LOAD_STOP_THRESHOLD else ""
    stdscr.addstr(0, 0, f"╔══════════════ {title} MODE{over} ═══════════════╗")
    stdscr.addstr(1, 0, "║    STS3215 舵机键盘控制         ║")
    stdscr.addstr(2, 0, "╚══════════════════════════════════╝")
    stdscr.addstr(3, 0, "")

    if mode == MODE_POSITION:
        deg_pos = pos * 360.0 / RESOLUTION
        deg_target = target_or_speed * 360.0 / RESOLUTION
        stdscr.addstr(4, 0, f"  位置: {pos:>4d}  ({deg_pos:>5.1f}°)")
        stdscr.addstr(5, 0, f"  目标: {target_or_speed:>4d}  ({deg_target:>5.1f}°)")
        stdscr.addstr(6, 0, f"  速度: {speed:>4d}")
        stdscr.addstr(7, 0, f"  步长: {pos_step:>4d}")
    else:
        stdscr.addstr(4, 0, f"  实际速度: {pos:>+5d}")
        stdscr.addstr(5, 0, f"  目标速度: {target_or_speed:>+5d}")
        stdscr.addstr(6, 0, f"  速度上限: {speed:>4d}")
        stdscr.addstr(7, 0, "")
    stdscr.addstr(8, 0, f"  负载: {load:>+4d}  (堵转=±1023)")

    bar_w = min(w - 4, 30)
    filled = int((abs(load) / 1023) * bar_w)
    bar = "█" * min(filled, bar_w) + "░" * (bar_w - min(filled, bar_w))
    warn = "⚠" if abs(load) > LOAD_STOP_THRESHOLD else " "
    stdscr.addstr(9, 0, f"  负载条 [{bar}] {warn}")

    stdscr.addstr(10, 0, "")
    stdscr.addstr(11, 0, "  ─── 操作 ───")
    if mode == MODE_POSITION:
        stdscr.addstr(12, 0, "  ↑ / ↓    旋转方向")
        stdscr.addstr(13, 0, "  ← / →    调节速度")
        stdscr.addstr(14, 0, "  [ / ]    步长")
        stdscr.addstr(15, 0, f"  SPACE     急停  负载阈值:{LOAD_STOP_THRESHOLD}")
        stdscr.addstr(16, 0, "  h         中位")
    else:
        stdscr.addstr(12, 0, "  ↑         正转")
        stdscr.addstr(13, 0, "  ↓         反转")
        stdscr.addstr(14, 0, "  ← / →     速度上限")
        stdscr.addstr(15, 0, f"  SPACE     停止  负载阈值:{LOAD_STOP_THRESHOLD}")
        stdscr.addstr(16, 0, "  h         反向")
    stdscr.addstr(17, 0, "  m  切换模式")
    stdscr.addstr(18, 0, "  r  刷新  ESC/q 退出")

    if mode == MODE_POSITION and w > 6:
        bar_w2 = min(w - 6, 36)
        filled = int((target_or_speed / (RESOLUTION - 1)) * bar_w2)
        bar2 = "█" * filled + "░" * (bar_w2 - filled)
        stdscr.addstr(19, 0, f"  [{bar2}]  0°{' ' * (bar_w2 - 6)}360°")

    stdscr.refresh()


def main(stdscr, port="/dev/ttyACM0", servo_id=1):
    curses.curs_set(0)
    stdscr.keypad(True)
    stdscr.nodelay(True)

    stdscr.addstr(0, 0, f"正在连接舵机 {port}  ID={servo_id} ...")
    stdscr.refresh()

    try:
        servo = STS3215(port=port, servo_id=servo_id)
    except serial.SerialException as e:
        stdscr.addstr(1, 0, f"❌ 无法打开串口: {e}")
        stdscr.addstr(2, 0, "请检查：")
        stdscr.addstr(3, 0, "  1. 驱动板是否通过 USB 连接到电脑")
        stdscr.addstr(4, 0, f"  2. 串口路径是否正确 (当前: {port})")
        stdscr.addstr(5, 0, "  3. 是否有权限访问 (sudo usermod -aG dialout $USER)")
        stdscr.addstr(7, 0, "按任意键退出...")
        stdscr.nodelay(False)
        stdscr.getch()
        return

    try:
        servo.enable_torque()
        servo.set_acceleration(254)
        pos = servo.read_position()
        if pos is None:
            raise ConnectionError("舵机无应答")
    except Exception as e:
        stdscr.addstr(1, 0, f"❌ 舵机通信失败: {e}")
        stdscr.addstr(2, 0, "请检查：")
        stdscr.addstr(3, 0, "  1. 舵机供电 (12V)")
        stdscr.addstr(4, 0, f"  2. 舵机 ID 是否为 {servo_id}")
        stdscr.addstr(5, 0, "  3. 波特率 (默认 1,000,000)")
        stdscr.addstr(7, 0, "按任意键退出...")
        stdscr.nodelay(False)
        stdscr.getch()
        servo.close()
        return

    mode = MODE_POSITION
    target_pos = pos
    wheel_speed = 0
    speed = 1000
    pos_step = 10

    running = True
    while running:
        load = servo.read_load() or 0
        overloaded = abs(load) > LOAD_STOP_THRESHOLD

        if mode == MODE_POSITION:
            pos = servo.read_position() or pos
            draw_ui(stdscr, servo, pos, target_pos, speed, pos_step, mode, load)
            if overloaded:
                target_pos = pos
                servo.set_goal_velocity(0)
            else:
                servo.set_goal_velocity(speed)
            servo.set_goal_position(target_pos)
        else:
            vel = servo.read_velocity() or 0
            draw_ui(stdscr, servo, vel, wheel_speed, speed, pos_step, mode, load)
            if overloaded:
                wheel_speed = 0
            servo.set_wheel_speed(wheel_speed)

        key = stdscr.getch()

        if key == ord(' '):
            servo.emergency_stop()
            if mode == MODE_POSITION:
                p = servo.read_position()
                if p is not None:
                    pos = target_pos = p
                speed = 0
            else:
                wheel_speed = 0

        if mode == MODE_POSITION:
            if key == curses.KEY_UP:
                target_pos = min(RESOLUTION - 1, target_pos + pos_step)
            elif key == curses.KEY_DOWN:
                target_pos = max(0, target_pos - pos_step)
            elif key == curses.KEY_RIGHT:
                speed = min(MAX_SPEED, speed + 100)
            elif key == curses.KEY_LEFT:
                speed = max(0, speed - 100)
            elif key == ord('['):
                pos_step = max(1, pos_step - 1)
            elif key == ord(']'):
                pos_step = min(200, pos_step + 1)
            elif key in (ord('h'), ord('H')):
                target_pos = RESOLUTION // 2
        else:
            if key == curses.KEY_UP:
                wheel_speed = min(speed, wheel_speed + 50)
            elif key == curses.KEY_DOWN:
                wheel_speed = max(-speed, wheel_speed - 50)
            elif key == curses.KEY_RIGHT:
                speed = min(MAX_SPEED, speed + 100)
                wheel_speed = max(-speed, min(speed, wheel_speed))
            elif key == curses.KEY_LEFT:
                speed = max(100, speed - 100)
                wheel_speed = max(-speed, min(speed, wheel_speed))
            elif key in (ord('h'), ord('H')):
                wheel_speed = -wheel_speed

        if key in (ord('m'), ord('M')):
            mode = MODE_WHEEL if mode == MODE_POSITION else MODE_POSITION
            servo.set_operating_mode(mode)
            if mode == MODE_POSITION:
                pos = servo.read_position() or 2048
                target_pos = pos
                wheel_speed = 0

        if key in (ord('r'), ord('R')):
            if mode == MODE_POSITION:
                p = servo.read_position()
                if p is not None:
                    pos = target_pos = p

        if key in (27, ord('q'), ord('Q')):
            running = False

        time.sleep(0.02)

    servo.close()
    stdscr.clear()
    stdscr.addstr(0, 0, "舵机已关闭力矩，安全退出。")
    stdscr.refresh()
    time.sleep(0.5)


# ── 入口 ──────────────────────────────────────────────────────

if __name__ == "__main__":
    import argparse

    parser = argparse.ArgumentParser(
        description="Feetech STS3215 舵机键盘控制",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
示例：
  python control_sts3215.py
  python control_sts3215.py --port /dev/ttyACM0 --id 1
  python control_sts3215.py --port COM3 --id 2 --baud 1000000
        """,
    )
    parser.add_argument("--port", default="/dev/ttyACM0", help="串口路径 (默认: /dev/ttyACM0)")
    parser.add_argument("--id", type=int, default=1, help="舵机 ID (默认: 1)")
    parser.add_argument("--baud", type=int, default=1_000_000, help="波特率 (默认: 1000000)")
    args = parser.parse_args()

    curses.wrapper(lambda stdscr: main(stdscr, port=args.port, servo_id=args.id))
