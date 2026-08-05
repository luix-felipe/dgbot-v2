# Convenções de Desenvolvimento

## Nomes

- Pacotes: `dgbot_<dominio>`.
- Executáveis e nós: `snake_case`.
- Tópicos, serviços e actions: nomes relativos em `snake_case`.
- Frames TF: `snake_case`, sem `/` inicial.
- Launch files: `<cenario>.launch.py`.
- Configurações: YAML agrupado por pacote e finalidade.

Nomes públicos não devem incluir números de dispositivo, portas seriais ou
detalhes de fabricante quando isso impedir a troca do backend.

## Organização

- Código e configuração pertencem ao pacote responsável.
- `dgbot_bringup` compõe pacotes; não implementa drivers.
- `dgbot_description` descreve o robô; não decide missões.
- Hardware real e simulado devem possuir seleção explícita.
- Artefatos gerados ficam em `build/`, `install/`, `log/` ou `artifacts/`.

## Linguagens

- Nós, drivers, plugins, safety e ferramentas executadas continuamente são
  implementados prioritariamente em C++.
- Launch files são escritos em Python (`*.launch.py`).
- Python permanece permitido para testes e ferramentas offline quando reduzir
  complexidade; um nó de runtime em Python exige justificativa documentada.
- Pacotes com código C++ usam `ament_cmake`, warnings de compilador e testes.

## Qualidade

Cada etapa deve incluir:

1. contrato de entradas, saídas e frames;
2. configuração mínima reproduzível;
3. teste automatizado quando aplicável;
4. roteiro de validação manual;
5. atualização da documentação.

Antes de integrar:

```bash
colcon build --symlink-install
colcon test
colcon test-result --verbose
```

## Referências externas

Exemplos e tutoriais devem seguir a política de autoridade, compatibilidade e
licenciamento descrita em [Referências Técnicas](../references.md). Material de
outra distribuição ROS 2 é aprendizado, não API válida automaticamente no
Jazzy.

## Segurança

- Nunca publicar comandos de movimento sem uma autoridade de comando definida.
- Ausência, atraso ou invalidez de comando deve resultar em estado seguro.
- Integração real requer limites, timeout, E-stop físico e validação incremental.
- Segredos, endereços locais e credenciais não entram no Git.
