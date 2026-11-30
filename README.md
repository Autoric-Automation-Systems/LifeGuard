# LifeGuard

Protótipo em Python para testar um fluxo de alerta de piscina no Windows e
Linux; os testes iniciais deste projeto foram feitos no Windows. Usa uma
piscina simulada com modo manual e simulação automática; o app registra os
eventos e avisa quando o tempo configurado é ultrapassado.

## Executar

Requer Python 3.10+ com Tkinter disponível e Pillow para carregar retratos locais
PNG, JPG/JPEG e BMP na cena. Instale as dependências antes de iniciar:

```powershell
py -m pip install -r requirements.txt
py lifeguard.py
py -m unittest -v
```

No Linux, instale com `python3 -m pip install -r requirements.txt`, use
`python3 lifeguard.py` para iniciar e `python3 -m unittest -v` para executar os
testes. A instalação do Tkinter pode depender da distribuição Linux utilizada.

O código está dividido no pacote `lifeguard`: `domain.py` contém o modelo e as
regras de monitoramento, `storage.py` concentra a persistência SQLite,
`integrations.py` mantém a integração opcional com Home Assistant e `ui.py`
coordena o app. A tela principal e a cena da piscina ficam em `main_view.py` e
`pool_scene.py`; cadastros, histórico e configurações usam módulos próprios.
Os recursos visuais são carregados de `assets/images/`, com os caminhos
centralizados em `resources.py`.
`simulation.py` implementa os passos determinísticos da simulação e
`presentation.py` prepara os marcadores visuais. `lifeguard.py` permanece como
ponto de entrada simples.

O cadastro e as configurações ficam em um banco SQLite local no diretório de
dados do usuário. Responsáveis podem ter email e telefone opcionais; o telefone
é salvo no formato brasileiro `(DD) 9XXXX-XXXX` ou `(DD) XXXX-XXXX`. Dependentes
têm nome, foto opcional e responsável associado. O email exibido para o
dependente é o do responsável; dependentes não têm campo de telefone próprio.
A foto local associada ao cadastro é exibida como miniatura na cena simulada.
Quando estiver ausente, inacessível ou não puder ser lida, a cena identifica
claramente o marcador como **SEM FOTO**. As miniaturas são mantidas em cache
local durante a execução. Fotos não são enviadas pela internet nem usadas para
identificar rostos. Para editar, abra **Pessoas e cadastros**, selecione um
cadastro e escolha **Editar cadastro**. A foto pode ser trocada ou removida
apagando o caminho; a edição mantém a validação de responsável para dependentes
e não modifica os vínculos de outros cadastros. Ao escolher uma foto, arraste
na janela de corte para selecionar a área desejada; também é possível usar a
foto inteira. O corte é salvo como uma nova imagem local, sem alterar o original.

O menu **Navegação > Eventos e histórico** mostra os eventos persistentes de
submersão, emersão e tempo excedido, com pessoa, data/hora e duração quando
aplicável. Eventos com 30 dias ou mais são removidos automaticamente. A tela
também tem um botão para apagar todo o histórico, com confirmação.
Como o protótipo é um app local de usuário único, esse menu ainda não exige
login ou perfil administrativo.

Na tela principal, a área da piscina é o foco visual: mostra uma ilustração
quando nenhuma imagem está configurada, um contorno opcional e marcadores de
pessoas cujos estados são simulados. O cabeçalho identifica explicitamente a
simulação estática e a ausência de câmera. O painel lateral direito organiza as
ações nas abas **Escolher**, **Cadastros** e **Eventos**: escolha uma pessoa e
controle a simulação, pesquise/edite cadastros ou consulte os eventos recentes
e abra o histórico completo. Os menus superiores continuam disponíveis como
atalhos. Alertas de limite aparecem em uma faixa destacada, separada do status,
e permanecem visíveis até a pessoa emergir ou o alerta ser dispensado.

Em **Configurações**, escolha opcionalmente uma imagem local estática e use
**Espaço da piscina > Delimitar área** para marcar um contorno poligonal com
pelo menos três pontos. O caminho da imagem e o polígono são salvos localmente;
os pontos são proporcionais à imagem/quadro. Não mova ou apague a imagem depois
de configurá-la. As imagens são lidas por `tk.PhotoImage`:
PNG e GIF são suportados, assim como PGM e PPM nas versões usuais do Tk
incluídas com Python. O GIF exibe apenas seu primeiro quadro. A disponibilidade
depende do Tk instalado; formatos como JPG/JPEG não são suportados diretamente.

Use **Iniciar modo automático** para movimentar as pessoas cadastradas na cena,
usando seus retratos locais quando disponíveis. Se não houver pessoas
cadastradas, o app mantém o fallback de pessoas demonstrativas `Pessoa1` e
`Pessoa2`. A cena identifica cada pessoa e estado como simulado. O app alterna
deterministicamente entre superfície e submersão e registra submersão, emersão
e tempo excedido no histórico. **Parar modo automático** interrompe o timer e
registra emersão para quem ainda estiver submerso. Consulte os eventos recentes
e o histórico completo pela aba **Eventos** ou pelo menu **Navegação**.
A simulação automática usa somente o timer da interface
Tk, não inicia threads e não envia alertas ao Home Assistant.
As pessoas caminham por toda a cena durante a superfície, independentemente do
contorno configurado. Na janela de submersão, quem estiver fora da área se move
em direção ao interior; ao iniciar uma submersão dentro do polígono, permanece
no local até a emersão simulada. Assim, a delimitação continua limitando os
eventos e o temporizador consegue atingir o limite de alerta.

O modo manual continua disponível para selecionar uma pessoa e registrar sua
submersão/emersão. O botão **Simular pessoa nova detectada** cria registros
persistentemente com os nomes `Pessoa1`, `Pessoa2` e assim por diante. Ele não
captura uma imagem: salvar uma face na primeira detecção depende da integração
futura com uma câmera e um detector.

## Ajuda e imagens do projeto

O menu **Ajuda** oferece o conteúdo de ajuda e a opção **Sobre o LifeGuard**.
O app usa `assets/images/logo.png` no cabeçalho, `assets/images/logo-dev.png`
na tela Sobre e os arquivos em `assets/images/favicon_io/` como ícone da
janela. A tela Sobre identifica a Autoric Automação e Sistemas e oferece acesso
a [www.autoric.com.br](https://www.autoric.com.br).

Para a imagem estática da piscina, escolha um arquivo separado em
**Configurações > Escolher**. Os logos e favicons são recursos da interface,
não substituem a imagem da piscina.

## Teste do alarme Home Assistant

Em Configurações, informe a URL base e a entidade `switch` que deve ser ligada.
Defina um token de acesso de longa duração na variável de ambiente
`LIFEGUARD_HA_TOKEN` antes de iniciar o app. No modo manual, ao atingir o limite,
o protótipo emite um alerta sonoro local e tenta ligar essa entidade. Falhas de
configuração ou conexão aparecem na barra de status. A simulação automática não
chama essa integração.

## Limites importantes

Este é apenas um protótipo de interface e fluxo de alertas. A imagem é estática;
os marcadores e estados são simulados, mesmo quando usam retratos de cadastros.
O polígono restringe os eventos simulados de submersão e alerta, não o movimento
pela cena; isso não equivale a uma detecção real. O app não captura vídeo, não
detecta submersão, não reconhece pessoas automaticamente e não deve ser usado
para monitoramento real ou como substituto de supervisão humana ou equipamento
de segurança certificado. Câmeras USB/IP e reconhecimento facial ainda não
estão implementados. O alarme do Home Assistant também não foi validado para
uso crítico.
