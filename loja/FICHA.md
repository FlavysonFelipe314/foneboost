# FoneBoost na Microsoft Store

Tudo o que o Partner Center pede, na ordem em que aparece. As imagens estão em [`imagens`](imagens).

## 1. Cadastro (só você pode fazer)

1. Entre em <https://storedeveloper.microsoft.com> e escolha **Get started for free** e **Individual developer**.
   Comece por esse endereço; por outros caminhos pode aparecer o cadastro antigo, que é pago.
2. Entre com a sua conta Microsoft pessoal e confirme a identidade com documento e selfie, pelo celular.
3. No Partner Center, abra **Apps e jogos**, crie um produto do tipo **MSIX** e reserve o nome **FoneBoost**.
4. Em **Identidade do produto**, copie `Package/Identity/Name`, `Package/Identity/Publisher` e `PublisherDisplayName`.
   Não são segredos. Eles vão no começo de [`instalador/msix.py`](../instalador/msix.py), e o pacote é gerado de novo:

```powershell
python instalador/msix.py <pasta do app gerado> <pasta de trabalho>
```

O pacote sai em `instalador/FoneBoost.msix`. Não precisa de assinatura: a Store assina.

## 2. Preço e disponibilidade

Gratuito, todos os mercados, visível na Store.

## 3. Propriedades

| Campo | Valor |
|---|---|
| Categoria | Música |
| Acessa informações pessoais? | Sim (microfone, na tela de voz) |
| Política de privacidade | `https://flavysonfelipe314.github.io/foneboost/privacidade/` |
| Site | `https://flavysonfelipe314.github.io/foneboost/` |
| Suporte | `https://github.com/FlavysonFelipe314/foneboost/issues` |

Classificação etária: responda o questionário como aplicativo utilitário. O FoneBoost não tem conteúdo sensível, compras,
conversa entre usuários, anúncios nem compartilhamento de localização.

## 4. Ficha em português (Brasil)

**Descrição**

```text
O FoneBoost precisa de uma segunda saída de som no PC além do fone, como o alto-falante do notebook ou a saída da placa-mãe. Para levar a voz tratada a programas de chamada, é preciso instalar à parte um cabo de áudio virtual.

Seu fone pode mais do que você ouve hoje. O FoneBoost aumenta o volume além do 100% do Windows, equaliza e ajusta o som para o que está tocando. Funciona com fones com fio ou Bluetooth, de qualquer marca, porque o tratamento acontece no computador.

VOLUME E EQUALIZADOR
Reforce o som em até 12 dB, com um limitador que segura os picos. Desenhe a curva em dez faixas, use os perfis prontos ou salve os seus. Cada fone guarda os próprios ajustes.

MODO AUTOMÁTICO
Uma rede neural que roda no seu PC percebe se toca música, fala ou vídeo, junta outras pistas e escolhe o perfil. Na dúvida, deixa o som neutro.

PAINEL RÁPIDO
Um atalho de teclado abre volume, reforço e perfis por cima do que você está fazendo. Clicou fora, ele some.

SUA VOZ
Reduza o ruído do microfone, escolha um tom, grave e compare o antes e o depois.

PRIVACIDADE
Sem conta e sem anúncio. O som é tratado no seu computador e não é enviado para a internet.

BOM SABER
O áudio ganha um pequeno atraso; em jogos de reação rápida, prefira desligar o efeito. Programas que usam o fone em modo exclusivo não são tratados. Volume alto por muito tempo faz mal à audição: suba aos poucos e faça pausas.
```

**Descrição curta**

```text
Mais volume, equalizador e som ajustado por IA para qualquer fone, com ou sem fio. Tudo roda no seu PC, de graça, sem conta e sem anúncio.
```

**Recursos** (um por linha)

```text
Reforço de até 12 dB além do 100% do Windows, com limitador
Equalizador de dez faixas com espectro ao vivo
Perfis prontos e perfis seus, guardados por fone
Modo Automático com IA que roda no próprio computador
Painel rápido com atalho de teclado
Controle da música que está tocando
Redução de ruído e gravação do microfone
Tema claro e escuro
```

**Termos de pesquisa** (até sete)

```text
equalizador
aumentar volume
volume do fone
fone bluetooth
reforço de graves
som para fone
redução de ruído
```

**Requisitos:** uma segunda saída de som além do fone. Microfone, só para a tela de voz.

**Novidades desta versão:** deixe em branco no primeiro envio.

**Imagens**

| Arquivo | Legenda |
|---|---|
| `1-volume.png` | Volume, reforço e perfis em uma tela só. |
| `2-equalizador.png` | Equalizador de dez faixas com espectro ao vivo. |
| `3-painel.png` | O painel rápido abre com um atalho de teclado. |
| `4-voz.png` | Redução de ruído e gravação do microfone. |
| `5-tema.png` | O tema escuro. |
| `icone-300.png` | Ícone do aplicativo, 1:1. |

## 5. Opções de envio

**Por que o app usa `runFullTrust`** (em inglês, para a equipe de certificação)

```text
FoneBoost is a packaged Win32 desktop app (Python and Flutter). It needs runFullTrust to run as a full-trust process. It uses desktop audio APIs (WASAPI process loopback and Core Audio) to capture the sound playing on the PC, apply equalization, gain and a limiter in real time, and play it on the user's headphones. It also uses a notification area icon, a global keyboard shortcut chosen by the user, and a helper process from the same package that restores the user's original audio settings if the app closes unexpectedly. It does not install drivers or services and does not require administrator rights. All audio is processed locally and nothing is uploaded.
```

**Notas para a certificação**

```text
No account is needed. Please test on a PC with two audio outputs: headphones (wired or Bluetooth) and the built-in speakers. With a single output the effect cannot be turned on; this is expected and is stated in the description.

1. Connect headphones and open FoneBoost.
2. Click "Ligar efeito" (turn effect on) and play any audio. While it is on, Windows shows the speakers as the default device and muted. This is by design: the app captures that audio and plays the processed version on the headphones.
3. Move "Reforço" (boost) or choose a profile to hear the change.
4. Click "Desligar efeito" (turn effect off). The original default device, volume and mute state are restored.

Closing the window keeps the app in the notification area. To exit, right-click its icon and choose "Sair".
The microphone is used only after the user clicks "Ligar microfone" on the "Voz" page.
The app uses local audio classification (YAMNet). It has no generative AI.
```
