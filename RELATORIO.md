# Relatório

> [!CAUTION]
>
> - Você <ins>**não**</ins> **pode utilizar ferramentas de IA para escrever este relatório**.

## Identificação

- **Nome**: <mark>Daniel Gutschwager</mark>
- **Cartão UFRGS:** <mark>315708</mark>

## Dados utilizados

> [!IMPORTANT]
>
> - Os dados utilizados devem ser informados como **links** para as fontes originais.
> - Se houver mais de um conjunto de dados, liste todos separadamente.
> - Para cada conjunto de dados, inclua também uma **descrição curta** explicando os dados.

1. **Dataset 1**: <mark>https://owid-public.owid.io/data/co2/owid-co2-data.csv</mark>
    * **Descrição curta**: <mark>Estatisticas de diversos paises da relação de produção e consumo  de CO2 pelas nações ao longo do tempo</mark>
2. **Dataset 2**: <mark>(https://data.worldbank.org/indicator/NY.GDP.PCAP.PP.KD)</mark>
    * **Descrição curta**: <mark>Pib per capta das principais nações ao longo do</mark>
3. ...

## Código-fonte da visualização

> [!IMPORTANT]
>
> - Indique abaixo onde está, dentro deste repositório, o código-fonte usado para gerar a visualização.

- **Arquivo principal**: <mark>src\gerar_visualizacao.py</mark>
- **Arquivos complementares (se houver)**: <mark>`<preencher>`</mark>

## Imagem da visualização gerada

> [!IMPORTANT]
>
> - Insira aqui uma imagem da visualização criada por você. Troque `imagem-da-visualizacao.png` pelo caminho correto do arquivo no repositório. 
> - Se você criou alguma visualização interativa, então descreva aqui como acessá-la. Por exemplo, se for uma página HTML, coloque o link, ou se for uma visualização 3D, descreva como compilar e executar o código. 

<mark>`<preencher abaixo>`</mark>

![Visualização resultante](visualizacao_co2_pib.png)

## Descrição da visualização

### Legenda (*caption*)

> [!IMPORTANT]
>
> - Escreva um texto curto explicando como interpretar a visualização. Descreva os elementos visuais, eixos, cores, símbolos ou interações relevantes.
> - Este texto seria a legenda (*caption*) que acompanharia a figura em uma publicação, por exemplo.

<mark>Visualização coordenada em dois painéis comparando crescimento econômico e emissões de CO₂ (combustíveis fósseis e cimento) entre países desenvolvidos e em desenvolvimento de 1990 a 2024. Ambos os painéis compartilham a mesma codificação: azul (■) para o PIB per capita em PPP (US$ internacionais constantes de 2021),verde-petróleo (●) para emissões territoriais por produção e laranja (◆) para emissões ajustadas pelo comércio internacional (consumo). O Painel A (esquerda) apresenta séries temporais em small multiples separadas por grupo — países desenvolvidos na linha superior e países em desenvolvimento (Sul Global) na linha inferior — em uma escala vertical compartilhada logarítmica de base 2 (1990 = 1×), na qual distâncias verticais iguais representam a mesma razão multiplicativa. a área sombreada abaixo de 1× indica redução frente a 1990. O Painel B (direita) mostra os níveis absolutos em 2024 (tCO₂/hab) para 12 economias ordenadas pelo consumo per capita; faixas de fundo bege destacam países em desenvolvimento, nomes em negrito correspondem aos países exibidos no Painel A, setas horizontais conectam produção a consumo (laranja para a direita = importador líquido; verde-petróleo para a esquerda = exportador líquido) e a coluna à direita exibe o saldo percentual entre consumo e produção.</mark>

### Conclusão demonstrada pela visualização

> [!IMPORTANT]
>
> - Escreva uma conclusão curta sobre os dados com base na visualização.
> - Explique qual insight, padrão ou tendência pode ser observado.

<mark>`A idea da visualiação é quebrar um ideia de senso comum que os paises ricos, produzem cada vez mais CO2, tendo como justificativa os constantes avanços industrias. A vizualição mostra que na realidade a tendêmcia é justamente o oposto com todos os paises ricos, tendendo a produzir menos CO2, apesar de constantenmente subirem o pib per capta. A ideia não isentar esses paises da culpa, mas talvez instigar o pensamento sobre a tarcerização da produção de carbono em paises estrangeiros gerando riqueza sem manchar a propria imagem. Algo que conseguimos constatar se considerarmos o lado direito da vizualização onde vemos os paises subdesenolvidos exportando CO2, nos conseguimos ver que mesmo com a as tendencias de diminuição de consumo de CO2 por habitante, os paises ricos ainda importam. Ou seja eles tem a virtude de mostrar os indicadores de consumo diminuindo, mesmo ainda dependendo de excedente positivo de outros paises>`</mark>
