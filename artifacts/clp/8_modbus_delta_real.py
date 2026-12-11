"""
AMR Modbus TCP — CLP Delta ISPSoft
IP: 192.168.1.5 | Porta: 502 | Slave: 1
SEM valores negativos — sem ré

Sequência:
  1. Habilitar: D20000=15, D20030=15, D20050=15, D20070=15
  2. Escrever velocidades: D20006, D20036, D20056, D20076
  3. M100 = envia velocidades para todos os IDs + seta memórias
"""
from pymodbus.client import ModbusTcpClient
import time, sys, threading

CLP_IP    = "192.168.1.5"
CLP_PORT  = 502
SLAVE     = 1
MAX_RPM   = 3000

# Registradores D
D_HABILITAR  = {'FL':20000, 'FR':20030, 'RL':20050, 'RR':20070}
D_VELOCIDADE = {'FL':20006, 'FR':20036, 'RL':20056, 'RR':20076}
D_ALARME     = {'FL':20001, 'FR':20031, 'RL':20051, 'RR':20071}

# Coils M
M_ENVIA_TODOS = 100   # M100 = envia velocidade para todos + seta memórias

# Cinemática Mecanum
WHEEL_CIRC = 0.3192
GEAR_RATIO = 20

client    = None
connected = False
lock      = threading.Lock()

def connect():
    global client, connected
    try:
        client = ModbusTcpClient(host=CLP_IP, port=CLP_PORT, timeout=3)
        connected = client.connect()
        print(f"{'✅' if connected else '❌'} CLP Delta {CLP_IP}:{CLP_PORT}")
        return connected
    except Exception as e:
        print(f"❌ Erro: {e}"); return False

def disconnect():
    global client, connected
    if client: client.close(); connected = False

def write_reg(address, value):
    if not connected: return False
    try:
        with lock:
            value = max(0, min(65535, int(abs(value))))
            r = client.write_register(address, value, slave=SLAVE)
            return not r.isError()
    except Exception as e:
        print(f"  ❌ D{address}={value}: {e}"); return False

def read_reg(address):
    if not connected: return None
    try:
        with lock:
            r = client.read_holding_registers(address, count=1, slave=SLAVE)
            return r.registers[0] if not r.isError() else None
    except: return None

def write_coil(address, value):
    if not connected: return False
    try:
        with lock:
            r = client.write_coil(address, bool(value), slave=SLAVE)
            return not r.isError()
    except Exception as e:
        print(f"  ❌ M{address}={value}: {e}"); return False

def habilitar_todos():
    """
    Habilita todos os motores escrevendo 15
    nos registradores D de habilitação.
    """
    print("\nHabilitando todos os motores...")
    for nome in ['FL','FR','RL','RR']:
        print(f"  D{D_HABILITAR[nome]} = 15 ({nome})")
        write_reg(D_HABILITAR[nome], 15)
        time.sleep(0.05)
    print("✅ Todos habilitados")

def enviar_velocidades(fl, fr, rl, rr):
    """
    1. Escreve RPM nos registradores D de velocidade
    2. Seta M100 — envia para todos IDs + seta memórias
    3. Limpa M100
    """
    fl = max(0, min(MAX_RPM, int(abs(fl))))
    fr = max(0, min(MAX_RPM, int(abs(fr))))
    rl = max(0, min(MAX_RPM, int(abs(rl))))
    rr = max(0, min(MAX_RPM, int(abs(rr))))

    # Escrever velocidades
    write_reg(D_VELOCIDADE['FL'], fl)
    write_reg(D_VELOCIDADE['FR'], fr)
    write_reg(D_VELOCIDADE['RL'], rl)
    write_reg(D_VELOCIDADE['RR'], rr)

    # M100 = envia para todos + seta memórias
    write_coil(M_ENVIA_TODOS, True)
    time.sleep(0.05)
    write_coil(M_ENVIA_TODOS, False)

    print(f"  FL={fl} FR={fr} RL={rl} RR={rr} RPM → M100 ✓")

def stop_todos():
    """Para todos zerando velocidades e setando M100."""
    enviar_velocidades(0, 0, 0, 0)
    print("⬛ STOP")

def ler_todos_status():
    print("\nStatus (alarmes):")
    for nome in ['FL','FR','RL','RR']:
        val = read_reg(D_ALARME[nome])
        print(f"  {nome}: D{D_ALARME[nome]} = {val}")

def mps_to_rpm(mps):
    return abs((mps / WHEEL_CIRC) * 60.0 * GEAR_RATIO)

def clamp(rpm):
    return min(MAX_RPM, max(0, int(rpm)))

# ── Movimentos Mecanum ────────────────────────────────────────────────────────
def frente(vel=0.3):
    """FL+ FR+ RL+ RR+ (todos giram, robô vai para frente)"""
    rpm = clamp(mps_to_rpm(vel))
    print(f"\n▶ FRENTE {rpm} RPM")
    enviar_velocidades(rpm, rpm, rpm, rpm)

def lateral_esq(vel=0.3):
    """FL=0 FR+ RL+ RR=0 (lateral esquerda Mecanum)"""
    rpm = clamp(mps_to_rpm(vel))
    print(f"\n▶ LATERAL ESQUERDA {rpm} RPM")
    enviar_velocidades(0, rpm, rpm, 0)

def lateral_dir(vel=0.3):
    """FL+ FR=0 RL=0 RR+ (lateral direita Mecanum)"""
    rpm = clamp(mps_to_rpm(vel))
    print(f"\n▶ LATERAL DIREITA {rpm} RPM")
    enviar_velocidades(rpm, 0, 0, rpm)

def rotacao_cw(vel=0.3):
    """Rotação horária — todos giram"""
    rpm = clamp(mps_to_rpm(vel))
    print(f"\n▶ ROTAÇÃO HORÁRIA {rpm} RPM")
    enviar_velocidades(rpm, rpm, rpm, rpm)

def rotacao_ccw(vel=0.3):
    """Rotação anti-horária — todos giram"""
    rpm = clamp(mps_to_rpm(vel))
    print(f"\n▶ ROTAÇÃO ANTI-HORÁRIA {rpm} RPM")
    enviar_velocidades(rpm, rpm, rpm, rpm)

def teste_motor(nome, rpm=300):
    """Testa motor individual."""
    print(f"\nTestando {nome} a {rpm} RPM por 3s")
    enviar_velocidades(
        rpm if nome=='FL' else 0,
        rpm if nome=='FR' else 0,
        rpm if nome=='RL' else 0,
        rpm if nome=='RR' else 0,
    )
    time.sleep(3)
    ler_todos_status()
    stop_todos()
    print(f"  ■ Parado")

def menu():
    print("\n" + "="*55)
    print(f"  AMR MODBUS — CLP DELTA | {CLP_IP}")
    print(f"  M100 = envia velocidades + seta memórias")
    print("="*55)
    print("  [1] Habilitar todos    [2] Status alarmes")
    print("  --- Movimentos ---")
    print("  [3] Frente 3s")
    print("  [4] Lateral Esquerda 3s")
    print("  [5] Lateral Direita 3s")
    print("  [6] Rotação Horária 3s")
    print("  [7] Rotação Anti-Horária 3s")
    print("  --- Motor individual ---")
    print("  [FL] [FR] [RL] [RR]")
    print("  [S] STOP | [0] Sair | [M] Menu")
    print("="*55)

def main():
    if not connect():
        print("Verifique cabo e IP do CLP.")
        sys.exit(1)

    # Sequência de inicialização
    print("\nSequência de inicialização:")
    print("  1. Habilitando motores...")
    habilitar_todos()
    print("  2. Zerando velocidades...")
    enviar_velocidades(0, 0, 0, 0)
    print("✅ Sistema pronto!\n")

    menu()

    try:
        while True:
            cmd = input("\nComando: ").strip().upper()
            if   cmd == '1': habilitar_todos()
            elif cmd == '2': ler_todos_status()
            elif cmd == '3': frente();       time.sleep(3); stop_todos()
            elif cmd == '4': lateral_esq();  time.sleep(3); stop_todos()
            elif cmd == '5': lateral_dir();  time.sleep(3); stop_todos()
            elif cmd == '6': rotacao_cw();   time.sleep(3); stop_todos()
            elif cmd == '7': rotacao_ccw();  time.sleep(3); stop_todos()
            elif cmd in ('FL','FR','RL','RR'): teste_motor(cmd)
            elif cmd == 'S': stop_todos()
            elif cmd == '0': break
            elif cmd == 'M': menu()
            else: print("Inválido. M=menu")
    except KeyboardInterrupt:
        print("\nCtrl+C...")
    finally:
        stop_todos()
        time.sleep(0.5)
        disconnect()
        print("Encerrado.")

if __name__ == '__main__':
    main()
