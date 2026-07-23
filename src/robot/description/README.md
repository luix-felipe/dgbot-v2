# dgbot_description

Pacote de descrição do DGBOT-V2.

Os arquivos em `urdf/` e `meshes/` foram preservados da implementação anterior
e ainda precisam passar por uma nova revisão geométrica e dinâmica.

Pendência conhecida: `dgbot_level0.urdf.xacro` carrega parâmetros do antigo
pacote `dgbot_hardware`, que ainda não existe nesta base. O XACRO não deve ser
considerado validado até essa dependência ser substituída por parâmetros locais
ou por uma interface de configuração definida na etapa de controle.

