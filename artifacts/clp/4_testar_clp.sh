#!/bin/bash
# ============================================================
# TESTE DE CONEXÃO COM CLP — Modbus TCP
# Use: bash 4_testar_clp.sh IP_DO_CLP
# ============================================================
CLP_IP=${1:-"192.168.1.10"}
CLP_PORT=${2:-502}

echo "============================================="
echo " Testando CLP Modbus TCP"
echo " IP: $CLP_IP | Porta: $CLP_PORT"
echo "============================================="

# Teste de ping
echo ""
echo "[1] Ping..."
ping -c 2 -W 2 $CLP_IP && echo "  Rede OK" || echo "  ERRO: CLP não responde ao ping"

# Teste de porta Modbus
echo ""
echo "[2] Porta Modbus $CLP_PORT..."
nc -z -w 2 $CLP_IP $CLP_PORT && echo "  Porta aberta OK" || echo "  ERRO: Porta $CLP_PORT fechada"

# Teste Modbus TCP com Python
echo ""
echo "[3] Comunicação Modbus..."
python3 << PYTHON
try:
    from pymodbus.client import ModbusTcpClient
    c = ModbusTcpClient(host='$CLP_IP', port=$CLP_PORT, timeout=3)
    if c.connect():
        r = c.read_holding_registers(0x0100, count=4, slave=1)
        if not r.isError():
            flags = r.registers[0]
            speed = r.registers[1]
            print(f'  Modbus OK!')
            print(f'  Flags:    {hex(flags)} (busy={bool(flags&1)} complete={bool(flags&2)} error={bool(flags&4)})')
            raw_spd = speed if speed <= 32767 else speed - 65536
            print(f'  Velocidade: {raw_spd/10.0:.1f} RPM')
        else:
            print(f'  Conectado mas erro na leitura: {r}')
        c.close()
    else:
        print('  ERRO: Não foi possível conectar ao CLP')
except ImportError:
    print('  pymodbus não instalado. Execute: pip3 install pymodbus')
except Exception as e:
    print(f'  ERRO: {e}')
PYTHON

echo ""
echo "============================================="
echo " Para testar escrita (habilitar motor 1):"
echo "   python3 -c \""
echo "   from pymodbus.client import ModbusTcpClient;"
echo "   c=ModbusTcpClient('$CLP_IP',$CLP_PORT);"
echo "   c.connect();"
echo "   c.write_register(0,1,slave=1);"  
echo "   print('Motor habilitado')\""
echo "============================================="
