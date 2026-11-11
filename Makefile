# Atalhos do workspace ROS 2. Consulte: make help; inspecione: make -n sim
# Organização por etapas inspirada em:
# https://github.com/cmosuea-arch/RV32-multicycle/blob/main/Makefile
# As receitas delegam a scripts/ws.sh, aos launches e ao runner de CI existente.
# Cada receita carrega seu próprio ambiente; não modifica o terminal chamador.

.DEFAULT_GOAL := help
SHELL := /bin/bash
.SHELLFLAGS := -eo pipefail -c
# build/test compartilham arquivos; make -j não deve executar perfis concorrentes.
.NOTPARALLEL:

ROOT := $(abspath $(dir $(lastword $(MAKEFILE_LIST))))
ROS_SETUP ?= /opt/ros/jazzy/setup.bash
OVERLAY ?= install/setup.bash
BUILD_TYPE ?= RelWithDebInfo
PACKAGES ?=
BACKEND ?=
GUI ?= true
HEADLESS ?= false
RVIZ ?= true
PAYLOAD ?= 0.0
# Apenas prontidão lógica de mock/sim; não habilita CLP ou drives físicos.
AUTO_ARM ?= true
MAP ?=
PARAMS_FILE ?=
MISSION_FILE ?=
BAG ?=
INSTALL_YES ?= false

# Exportar valores evita interpolá-los como código shell nas receitas.
export ROS_SETUP OVERLAY BUILD_TYPE PACKAGES BACKEND GUI HEADLESS RVIZ PAYLOAD
export AUTO_ARM MAP PARAMS_FILE MISSION_FILE BAG
export INSTALL_YES

.PHONY: help doctor list install-check install-plan install-deps build test test-results test-tools \
        description base sim localization slam navigation mission commissioning \
        status health shutdown ci ci-build ci-static ci-mock ci-motion-sim ci-simulation \
        sensors-offline sensors-replay autonomy-offline real hybrid real-sensors

help: ## Lista alvos, variáveis e exemplos; não carrega ROS nem inicia processos.
	@printf 'Uso: make <alvo> [VAR=valor]\nPrévia: make -n sim\n\n'
	@awk 'BEGIN {FS = ":.*## "} /^[a-zA-Z0-9_-]+:.*## / {printf "  %-20s %s\n", $$1, $$2}' "$(ROOT)/Makefile"
	@printf '\nVariáveis: ROS_SETUP OVERLAY BUILD_TYPE PACKAGES BACKEND GUI HEADLESS RVIZ PAYLOAD AUTO_ARM MAP PARAMS_FILE MISSION_FILE BAG INSTALL_YES\n'
	@printf 'Exemplos:\n  make build PACKAGES=dgbot_sensors\n  make base BACKEND=mock\n  make sim GUI=false HEADLESS=true RVIZ=false\n  make navigation MAP=/caminho/map.yaml\n\nCI: DGBOT_CI_DIR, DGBOT_CI_WORKERS e DGBOT_CI_RENDERING (software ou native) seguem scripts/ci.sh.\nReservados/bloqueados: real, hybrid, real-sensors.\n'

# 1. Preparação explícita; build/test nunca instalam dependências.
install-check: ## Confere ambiente geral e dependências deste workspace; sem instalação.
	@bash "$(ROOT)/scripts/install.sh" --check --workspace "$(ROOT)" --log-dir "$(ROOT)/artifacts/install"

install-plan: ## Mostra o plano de instalação para Ubuntu 24.04 nativo/WSL2.
	@bash "$(ROOT)/scripts/install.sh" --dry-run --workspace "$(ROOT)" --log-dir "$(ROOT)/artifacts/install"

install-deps: ## Instala via apt/rosdep; confirmação interativa ou INSTALL_YES=true.
	@case "$$INSTALL_YES" in \
	  false) bash "$(ROOT)/scripts/install.sh" --install --workspace "$(ROOT)" --log-dir "$(ROOT)/artifacts/install" ;; \
	  true) bash "$(ROOT)/scripts/install.sh" --install --yes --workspace "$(ROOT)" --log-dir "$(ROOT)/artifacts/install" ;; \
	  *) printf 'INSTALL_YES deve ser true ou false.\n' >&2; exit 2 ;; \
	esac

doctor: ## Confere Jazzy, ferramentas e presença do overlay, sem acessar dispositivos.
	@bash "$(ROOT)/scripts/ws.sh" doctor

list: ## Lista os pacotes ROS do src/; não exige build anterior.
	@bash "$(ROOT)/scripts/ws.sh" list

# 2. Build e testes locais. PACKAGES inclui dependências no build e seleciona testes.
build: ## Compila com symlink-install; PACKAGES vazio seleciona todo o workspace.
	@bash "$(ROOT)/scripts/ws.sh" build

test: ## Testa o build local e mostra os resultados, preservando o código de falha.
	@bash "$(ROOT)/scripts/ws.sh" test

test-results: ## Mostra os resultados existentes em build/, sem executar testes.
	@bash "$(ROOT)/scripts/ws.sh" test-results

test-tools: ## Testa os atalhos com comandos falsos; não inicia ROS ou Gazebo.
	@cd "$(ROOT)" && python3 -m pytest scripts/test_ws.py scripts/test_ci.py scripts/test_timing.py scripts/test_install.py -q

# 3. Perfis integrados existentes. Um perfil por domínio; Ctrl+C continua disponível.
description: ## Abre descrição/RViz; backend mock sem atuadores.
	@bash "$(ROOT)/scripts/ws.sh" description

base: ## Inicia rodas e safety; BACKEND=mock (padrão) ou sim.
	@bash "$(ROOT)/scripts/ws.sh" base

sim: ## Inicia fábrica e sensores simulados; sem missão automática.
	@bash "$(ROOT)/scripts/ws.sh" sim

localization: ## Inicia simulação com EKF; não é localização física.
	@bash "$(ROOT)/scripts/ws.sh" localization

slam: ## Inicia mapeamento no Gazebo; não salva/sobrescreve mapas automaticamente.
	@bash "$(ROOT)/scripts/ws.sh" slam

navigation: ## Inicia Nav2 simulado; não inicia missão automaticamente.
	@bash "$(ROOT)/scripts/ws.sh" navigation

mission: ## Executa explicitamente a missão A-B-A apenas na simulação.
	@bash "$(ROOT)/scripts/ws.sh" mission

commissioning: ## Inicia somente monitor e servidor Modbus sintéticos em loopback.
	@bash "$(ROOT)/scripts/ws.sh" commissioning

# Bancada de aceitação sintética, separada dos perfis de robô; domínio explícito.
sensors-offline: ## Inicia monitor passivo sem drivers; exige ROS_DOMAIN_ID exclusivo e local.
	@bash "$(ROOT)/scripts/ws.sh" sensors-offline

sensors-replay: ## Reproduz somente sensores de bag sintético validado; informar BAG e domínio exclusivo.
	@bash "$(ROOT)/scripts/ws.sh" sensors-replay

autonomy-offline: ## Inicia gate desabilitado e cliente IDLE sintéticos; sem Nav2, drivers ou missão automática.
	@bash "$(ROOT)/scripts/ws.sh" autonomy-offline

# 4. Inspecionar ou encerrar o perfil atual; sem atalhos de armamento/reset.
status: ## Lista nós e tópicos do ROS_DOMAIN_ID atual; somente consulta.
	@bash "$(ROOT)/scripts/ws.sh" status

health: ## Consulta /system/health; não habilita movimento.
	@bash "$(ROOT)/scripts/ws.sh" health

shutdown: ## Solicita shutdown coordenado; aceitação do serviço não comprova parada física.
	@bash "$(ROOT)/scripts/ws.sh" shutdown

# 5. Reaproveitar a CI; overlay próprio em artifacts/ci ou DGBOT_CI_DIR.
# make build não prepara esse overlay; executar ci-build antes dos demais gates.
ci: ## Executa ci-build, ci-static e ci-mock em sequência; sem Gazebo.
	@bash "$(ROOT)/scripts/ws.sh" ci

ci-build: ## Compila o overlay de CI com todos os gates de teste habilitados.
	@bash "$(ROOT)/scripts/ws.sh" ci-build

ci-static: ## Executa gates estáticos/unitários no overlay de CI já compilado.
	@bash "$(ROOT)/scripts/ws.sh" ci-static

ci-mock: ## Executa mocks, safety, bringup e TCP sintético no overlay de CI.
	@bash "$(ROOT)/scripts/ws.sh" ci-mock

ci-motion-sim: ## Executa o gate de movimento Mecanum headless no Gazebo.
	@bash "$(ROOT)/scripts/ws.sh" ci-motion-sim

ci-simulation: ## Executa regressões integradas de localização, SLAM, Nav2 e bringup.
	@bash "$(ROOT)/scripts/ws.sh" ci-simulation

# 6. Reservas explícitas, não aliases para mock/sim e sem fallback físico.
real hybrid real-sensors:
	@bash "$(ROOT)/scripts/ws.sh" "$@"
