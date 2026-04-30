Em um URDF, cada link tem três geometrias separadas:
<visual> — o que você vê no Gazebo e RViz. Não interage com a física.

<collision> — o que o motor de física e os sensores detectam. Geralmente uma versão simplificada do visual.

<inertial> — massa e momento de inércia.

A regra de ouro: visual pode ser detalhado, collision deve ser simples.