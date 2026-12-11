"""
AMR Modbus TCP — Controle físico motores TZMW04
CLP IP: 192.168.1.5 | Porta: 502
Slaves: FL=2, FR=3, RL=4, RR=5
"""
from pymodbus.client import ModbusTcpClient
import time, sys, threading

CLP_IP   = "192.168.1.5"
CLP_PORT = 502

MOTORS = {'FL': 2, 'FR': 3, 'RL': 4, 'RR': 5}
MOTOR_NAMES = {v: k for k, v in MOTORS.items()}

REG_MODBUS_EN  = 0x00
REG_DRV_EN     = 0x01
REG_TRAP_SPD   = 0x02
REG_ALARM      = 0x10
REG_ACT_SPD    = 0x12
REG_VOLTAGE    = 0x13
REG_SPD_TARGET = 0x1e
REG_CTRL_WORD  = 0x23
REG_STAT_WORD  = 0x24
REG_WORK_MODE  = 0x25

CW_ENABLE      = 0x000F
CW_DISABLE     = 0x0000
CW_FAULT_RESET = 0x0080

MAX_RPM    = 3000
WHEEL_CIRC = 0.3192
GEAR_RATIO = 20
WHEEL_LX   = 0.30
WHEEL_LY   = 0.25

client    = None
connected = False
lock      = threading.Lock()

def connect():
    global client, connected
    try:
        client = ModbusTcpClient(host=CLP_IP, port=CLP_PORT, timeout=3)
        connected = client.connect()
        if connected:
            print(f"Conectado ao CLP {CLP_IP}:{CLP_PORT}")
        else:
            print(f"Falha ao conectar ao CLP {CLP_IP}:{CLP_PORT}")
        return connected
    except Exception as e:
        print(f"Erro: {e}")
        return False

def disconnect():
    global client, connected
    if client:
        client.close()
        connected = False

def write_reg(slave, reg, value):
    if not connected: return False
    try:
        with lock:
            r = client.write_register(reg, int(value) & 0xFFFF, slave=slave)
            return not r.isError()
    except:
        return False

def read_reg(slave, reg):
    if not connected: return None
    try:
        with lock:
            r = client.read_holding_registers(reg, count=1, slave=slave)
            if r.isError(): return None
            val = r.registers[0]
            return val - 65536 if val > 32767 else val
    except:
        return None

def enable_motor(slave):
    name = MOTOR_NAMES.get(slave, str(slave))
    print(f"  Habilitando {name} (slave {slave})...")
    write_reg(slave, REG_MODBUS_EN, 1)
    time.sleep(0.05)
    write_reg(slave, REG_DRV_EN, 1)
    time.sleep(0.05)
    write_reg(slave, REG_WORK_MODE, 3)
    time.sleep(0.05)
    write_reg(slave, REG_CTRL_WORD, CW_ENABLE)
    time.sleep(0.1)

def enable_all():
    print("\nHabilitando todos os motores...")
    for name, slave in MOTORS.items():
        enable_motor(slave)
    print("Todos habilitados")

def set_speed(slave, rpm):
    rpm = max(-MAX_RPM, min(MAX_RPM, int(rpm)))
    write_reg(slave, REG_SPD_TARGET, rpm)

def stop_all():
    for slave in MOTORS.values():
        set_speed(slave, 0)

def disable_all():
    for slave in MOTORS.values():
        set_speed(slave, 0)
        write_reg(slave, REG_CTRL_WORD, CW_DISABLE)
    print("Todos desabilitados")

def reset_all_faults():
    for slave in MOTORS.values():
        write_reg(slave, REG_CTRL_WORD, CW_FAULT_RESET)
        time.sleep(0.1)
        write_reg(slave, REG_CTRL_WORD, CW_ENABLE)
    print("Alarmes resetados")

def read_status(slave):
    name  = MOTOR_NAMES.get(slave, str(slave))
    spd   = read_reg(slave, REG_ACT_SPD)
    volt  = read_reg(slave, REG_VOLTAGE)
    stat  = read_reg(slave, REG_STAT_WORD)
    alarm = read_reg(slave, REG_ALARM)
    if spd is None:
        print(f"  {name}: SEM RESPOSTA")
        return
    rpm = (spd or 0) / 10.0
    v   = (volt or 0) / 327.0
    sw  = stat or 0
    fault = "FALHA" if sw & 0x0008 else "OK"
    print(f"  {name}: RPM={rpm:.1f} V={v:.1f}V Status={hex(sw)} {fault} Alarm={hex(alarm or 0)}")

def print_all_status():
    print("\nStatus dos motores:")
    for name, slave in MOTORS.items():
        read_status(slave)

def mps_to_rpm(mps):
    return (mps / WHEEL_CIRC) * 60.0 * GEAR_RATIO

def mecanum_move(vx, vy, wz):
    l = WHEEL_LX + WHEEL_LY
    fl =  vx - vy - l * wz
    fr = -(vx + vy + l * wz)
    rl =  vx + vy - l * wz
    rr = -(vx - vy + l * wz)
    rpms = {'FL': mps_to_rpm(fl), 'FR': mps_to_rpm(fr),
            'RL': mps_to_rpm(rl), 'RR': mps_to_rpm(rr)}
    mx = max(abs(v) for v in rpms.values())
    if mx > MAX_RPM:
        f = MAX_RPM / mx
        rpms = {k: v*f for k,v in rpms.items()}
    for name, rpm in rpms.items():
        set_speed(MOTORS[name], rpm)
    print(f"  FL={rpms['FL']:.0f} FR={rpms['FR']:.0f} RL={rpms['RL']:.0f} RR={rpms['RR']:.0f} RPM")
    return rpms

def test_single(name):
    slave = MOTORS[name]
    print(f"\nTestando {name} (slave {slave})")
    enable_motor(slave)
    print("  +300 RPM por 2s...")
    set_speed(slave, 300)
    time.sleep(2)
    read_status(slave)
    print("  -300 RPM por 2s...")
    set_speed(slave, -300)
    time.sleep(2)
    read_status(slave)
    set_speed(slave, 0)
    print("  Parado")

def menu():
    print("\n" + "="*55)
    print("  AMR MODBUS — TZMW04 | CLP:", CLP_IP)
    print("  FL=slave2 | FR=slave3 | RL=slave4 | RR=slave5")
    print("="*55)
    print("  [1] Habilitar todos    [2] Status todos")
    print("  [3] Reset alarmes")
    print("  --- Movimentos ---")
    print("  [4] Frente 3s         [5] Re 3s")
    print("  [6] Lateral Esq 3s    [7] Lateral Dir 3s")
    print("  [8] Rotacao HOR 3s    [9] Rotacao AHOR 3s")
    print("  --- Motor individual ---")
    print("  [FL] [FR] [RL] [RR]")
    print("  [S] STOP | [D] Desabilitar | [0] Sair")
    print("="*55)

def main():
    if not connect():
        print("Verifique o cabo e o IP do CLP.")
        sys.exit(1)
    menu()
    try:
        while True:
            cmd = input("\nComando: ").strip().upper()
            if   cmd=='1': enable_all()
            elif cmd=='2': print_all_status()
            elif cmd=='3': reset_all_faults()
            elif cmd=='4':
                print("\nFRENTE 3s")
                mecanum_move(0.3, 0, 0); time.sleep(3); stop_all(); print("Parado")
            elif cmd=='5':
                print("\nRE 3s")
                mecanum_move(-0.3, 0, 0); time.sleep(3); stop_all(); print("Parado")
            elif cmd=='6':
                print("\nLATERAL ESQUERDA 3s")
                mecanum_move(0, 0.3, 0); time.sleep(3); stop_all(); print("Parado")
            elif cmd=='7':
                print("\nLATERAL DIREITA 3s")
                mecanum_move(0, -0.3, 0); time.sleep(3); stop_all(); print("Parado")
            elif cmd=='8':
                print("\nROTACAO HORARIA 3s")
                mecanum_move(0, 0, -0.5); time.sleep(3); stop_all(); print("Parado")
            elif cmd=='9':
                print("\nROTACAO ANTI-HORARIA 3s")
                mecanum_move(0, 0, 0.5); time.sleep(3); stop_all(); print("Parado")
            elif cmd in ('FL','FR','RL','RR'): test_single(cmd)
            elif cmd=='S': stop_all(); print("STOP")
            elif cmd=='D': disable_all()
            elif cmd=='0': break
            elif cmd=='M': menu()
            else: print("Invalido. M=menu")
    except KeyboardInterrupt:
        print("\nCtrl+C — parando...")
    finally:
        stop_all()
        time.sleep(0.5)
        disable_all()
        disconnect()
        print("Encerrado.")

if __name__ == '__main__':
    main()
