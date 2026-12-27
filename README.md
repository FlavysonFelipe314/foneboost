<p align="center"><img src="docs/img/icone.png" width="110" alt="Ícone do FoneBoost"></p>
<h1 align="center">FoneBoost</h1>
<p align="center">Mais volume, equalizador e som ajustado por IA para qualquer fone no Windows.<br>
Grátis, sem conta e sem enviar áudio para a internet.</p>
<p align="center">
<a href="https://flavysonfelipe314.github.io/foneboost/"><b>Conheça a página</b></a> ·
<a href="https://github.com/FlavysonFelipe314/foneboost/raw/download/FoneBoost.msi"><b>Baixe para Windows</b></a>
</p>

![Tela inicial do FoneBoost](docs/img/inicio.webp)

## O que ele faz

- **Reforço de até 12 dB** além do 100% do Windows, com limitador para o som não estourar.
- **Equalizador de dez faixas**, com perfis prontos, perfis seus e ajustes guardados por fone.
- **Modo Automático:** uma rede neural local percebe se toca música, fala, vídeo ou jogo e escolhe o perfil.
- **Limpar vozes**, para chamadas e aulas, e uma tela para tratar e gravar o seu microfone.
- **Painel rápido** ao lado do relógio, com atalho de teclado que você escolhe (`Ctrl+Alt+B` no início).
- **Controle da música** que está tocando no navegador, no Spotify e em outros programas.

## Instalação

Baixe o [instalador](https://github.com/FlavysonFelipe314/foneboost/raw/download/FoneBoost.msi) e siga as telas. Tudo vai dentro dele,
sem precisar de Python. Requer Windows 10 (versão 2004) ou 11, de 64 bits, e uma segunda saída de som, como o alto-falante do notebook.

O app não tem assinatura digital, então o Windows pode mostrar um aviso: clique em **Mais informações** e em **Executar assim mesmo**.

## Como funciona

```mermaid
flowchart LR
    P[Programas do PC] -->|captura do Windows| M[Motor de som]
    M -->|equalizador, ganho e limitador| F[Fone]
    M -->|último segundo de som| Y[YAMNet]
    W[Título, duração e programa] --> D[Decisão]
    Y --> D
    D -->|perfil| M
```

Não há driver. O Windows passa a tocar em uma saída muda, o app captura esse áudio pela API de *process loopback*,
trata em blocos de 10 ms e envia ao fone. Se o app cair, um processo vigia devolve a configuração original.

| Pasta | Responsabilidade |
|---|---|
| [`foneboost/audio`](foneboost/audio) | Captura, efeitos, fila com correção de relógio, saída e o processo do motor |
| [`foneboost/ia`](foneboost/ia) | Entrada da rede neural, leitura do contexto e regras de decisão |
| [`foneboost/sistema`](foneboost/sistema) | Fones conectados, bateria, mídia em execução e atalho global |
| [`foneboost/interface`](foneboost/interface) | Janela, painel rápido, bandeja e tela de abertura |
| [`avaliacao`](avaliacao) | Medição do modo Automático e resultados por gravação |
| [`testes`](testes) · [`instalador`](instalador) · [`docs`](docs) | Testes, empacotamento e página |

### Decisões de projeto

- **O som roda em um processo só dele.** A interface pode travar sem cortar a música.
- **A janela só existe enquanto é usada.** Ao fechar, ela é encerrada; ficam o som, o ícone e o atalho.
- **A rede neural não decide sozinha.** O YAMNet diz se há fala ou música, mas não sabe se aquilo é uma aula ou uma série.
  Por isso a decisão também usa o título, a duração e o programa. Na dúvida, o som fica neutro.
- **Limpar vozes exige evidência.** Aplicada em um filme, a limpeza apaga a trilha. Ela só liga em chamadas ou quando o título indica aula, palestra ou podcast.

## Quanto pesa

Medido com o efeito ligado, em um notebook com Ryzen 5 7520U e 8 GB:

| | Antes | Agora |
|---|---:|---:|
| Memória em uso, janela escondida | 316 MB | **110 MB** |
| Memória reservada, janela escondida | 1.162 MB | **156 MB** |
| Memória em uso, janela aberta e IA ligada | 374 MB | 385 MB |
| Memória reservada, janela aberta e IA ligada | 1.218 MB | **485 MB** |
| Instalado em disco | 255 MB | **174 MB** |
| Instalador | 93 MB | **76 MB** |

O motor usa cerca de 15% de um núcleo, perto de 2% desse processador, e quase nada em silêncio. De onde veio a diferença:

- O OpenBLAS, usado pelo NumPy, reservava uns 230 MB **por processo** para contas em vários núcleos que o app não faz.
- A janela em Flet consumia mais de 200 MB mesmo escondida.
- O cliente do Flet carregava plugins sem uso, como um reprodutor de vídeo de 28 MB. O [empacotamento](instalador/enxuga.py) os troca por bibliotecas vazias.
- A rede neural lê o modelo direto do arquivo, com o mesmo resultado e menos memória.

A janela aberta segue pesada, por causa do Flet. Era o preço de uma interface rica escrita só em Python.

## Avaliação da IA

O modo Automático foi medido com 44 gravações do Internet Archive (62 minutos) que não participaram do ajuste das regras.
A tabela mostra em que perfil o app passou o tempo:

| Conteúdo | Resultado |
|---|---|
| Música ao vivo (12) | Música em 98%, neutro em 2% |
| Música de estúdio (13) | Música em 90%, neutro em 10% |
| Palestras com “aula” no título (9) | Voz em 73%, neutro em 27% |
| Filmes sem pista no título (10) | Neutro em 43%, Filmes em 37%, Mais presença em 14%, Música em 5% |

A espera mediana até o perfil certo foi de 2 segundos. Em 4 dos 43 trechos de música e palestra, ele não apareceu.

**Limitações:**

- A amostra é pequena, e a duração e os títulos foram simulados. Sem “aula” ou algo parecido no título, uma palestra não recebe o perfil Voz.
- Shows só são tratados como “ao vivo” quando o título diz. Pelo som, a plateia quase nunca é reconhecida.
- Jogos são identificados pelo contexto, não pelo som.

Os números por gravação estão em [`resultado.json`](avaliacao/resultado.json). Para repetir: `python avaliacao/avaliar.py <pasta>`.

Quer ajudar no projeto? Veja o [guia de contribuição](CONTRIBUTING.md).

## Rodar pelo código

Com o Python 3.13 de 64 bits:

```powershell
git clone https://github.com/FlavysonFelipe314/foneboost
cd foneboost
python preparar.py
python FoneBoost.pyw
```

Testes: `python -m unittest discover -s testes -t .`

Instalador: precisa do PyInstaller, do [WiX 3.14](https://github.com/wixtoolset/wix3/releases) e, para a versão enxuta, do gcc. Rode `python instalador/gerar.py <pasta de trabalho> <pasta do WiX>`.

Pacote da Microsoft Store: [`instalador/msix.py`](instalador/msix.py) usa o SDK do Windows. Textos e imagens da ficha ficam em [`loja`](loja/FICHA.md).

## Limites conhecidos

- O áudio ganha um pequeno atraso. Em jogos de reação rápida, prefira desligar o efeito.
- Programas que usam o fone em modo exclusivo não são capturados.
- Levar a voz tratada ao Discord ou ao Meet exige um cabo de áudio virtual, como o VB-CABLE.
- Volume alto por muito tempo faz mal à audição. O limitador protege o sinal, não o ouvido.

## Créditos

[YAMNet](https://github.com/tensorflow/models/tree/master/research/audioset/yamnet) (Google, Apache 2.0),
[RNNoise](https://github.com/xiph/rnnoise) (Xiph.Org, BSD) e [Flet](https://flet.dev) (Apache 2.0).
A página usa as fontes Bricolage Grotesque e Instrument Sans (SIL OFL) e fotos do [Unsplash](https://unsplash.com/license), com os autores citados no rodapé. As fotos do app têm os autores em [assets/fones/CREDITOS.txt](assets/fones/CREDITOS.txt). Código sob a [licença MIT](LICENSE).

[Política de privacidade](https://flavysonfelipe314.github.io/foneboost/privacidade/).

Feito por [Flavyson Felipe](https://www.linkedin.com/in/flavysonfelipe/), com apoio do Claude Code.
