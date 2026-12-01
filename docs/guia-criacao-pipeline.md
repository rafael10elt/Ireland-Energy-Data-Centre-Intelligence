# Guia prático: baixar, transformar e carregar os dados

Este guia explica o pipeline do projeto e como reproduzir cada etapa. A ideia principal é separar quatro tarefas: **baixar**, **preservar**, **transformar/validar** e, opcionalmente, **carregar no banco**.

## Docker é o pipeline?

Não. O pipeline é o conjunto de etapas e scripts que movimenta e prepara os dados. Neste projeto, ele é executado em Python. Docker é usado somente para iniciar um PostgreSQL local de forma reproduzível. Não é necessário Docker para baixar os arquivos nem para transformá-los em CSV.

```text
Fontes oficiais → Python (download) → data/raw/ → Python (transformação e qualidade)
                                                       ↓
                                                data/processed/
                                                       ↓ opcional
                                         Docker: PostgreSQL local
```

## O que já foi feito neste workspace

Em 01/12/2026 foram baixados cinco arquivos oficiais. Os originais foram guardados em pastas com data/hora UTC em `data/raw/`; junto de cada arquivo há um `manifest.json` com fonte, URL, horário da captura, licença, tamanho e SHA-256. A primeira transformação também foi executada e produziu CSVs e relatórios `quality.json` em `data/processed/`. Os resultados e checksums estão em [data-inventory.md](data-inventory.md).

| Fonte | Adaptador | Arquivo original | Saída atual |
| --- | --- | --- | --- |
| CSO MEC02 | `extract/cso_mec02.py` | JSON-stat | 132 observações trimestrais |
| SEAI SEI01 | `extract/catalog.py` | JSON-stat | 117.216 células anuais/dimensionais |
| EirGrid System Data | `extract/catalog.py` | XLSX | 29.184 observações de 15 minutos |
| Met Éireann Glasnevin | `extract/catalog.py` | CSV | 31.257 aceitas; 8.000 duplicadas em quarentena |
| Met Éireann Dublin Airport | `extract/catalog.py` | CSV | 30.985 observações diárias |

Os dados brutos não foram editados. As saídas são uma primeira padronização, não uma análise validada. Os arquivos dentro de `data/` são ignorados pelo Git para evitar publicar cópias grandes ou redistribuir dados sem revisão de licença.

## 1. Preparar o ambiente Python

Execute no PowerShell, na pasta raiz do projeto. Python 3.11 ou superior é necessário.

```powershell
py -3.11 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
python -m pip install -e ".[dev,db]"
python -m energy_intel --help
```

Se o PowerShell bloquear a ativação do ambiente, abra um terminal que permita ativação de venv ou execute o Python do ambiente diretamente: `\.venv\Scripts\python.exe -m energy_intel --help`.

## 2. Baixar os arquivos novamente

Os comandos abaixo criam novas pastas de captura. Eles não sobrescrevem os downloads antigos. Primeiro defina o caminho do pacote para esta sessão de terminal:

```powershell
$env:PYTHONPATH = "src"
```

CSO MEC02 é obtido pela API JSON-stat do CSO:

```powershell
python -m energy_intel ingest-cso-mec02
```

Os outros quatro adaptadores podem ser executados individualmente:

```powershell
python -m energy_intel ingest-reference-sources --source seai_sei01
python -m energy_intel ingest-reference-sources --source eirgrid_system_data_qtr_hourly
python -m energy_intel ingest-reference-sources --source met_dublin_glasnevin
python -m energy_intel ingest-reference-sources --source met_dublin_airport_daily
```

Para tentar todas as fontes do catálogo de uma vez:

```powershell
python -m energy_intel ingest-reference-sources
```

Os endereços oficiais, nomes de arquivos, formatos esperados e atribuições estão cadastrados em `src/energy_intel/extract/catalog.py`; o endereço do CSO MEC02 está em `src/energy_intel/extract/cso_mec02.py`. Os adaptadores verificam o formato (por exemplo, JSON-stat ou XLSX válido), preservam os bytes originais e escrevem um manifesto. Se um provedor mudar o formato, o download pode parar na validação; examine a resposta antes de alterar o adaptador.

## 3. Transformar e conferir qualidade

```powershell
$env:PYTHONPATH = "src"
python -m energy_intel transform-raw
```

O transformador escolhe a captura mais recente de cada fonte e grava os arquivos em `data/processed/<fonte>/`. O código está em `src/energy_intel/transform/standardize.py`. Ele converte JSON-stat, XLSX e CSV para CSVs de grão original, conserva códigos e unidades publicados, testa chaves e campos básicos e cria `quality.json`. Registros rejeitados são gravados em um CSV separado com o motivo.

Antes de qualquer carga ou análise, confira:

1. `data/processed/<fonte>/quality.json`: recebidos, aceitos, rejeitados, duplicados e campos em branco.
2. O CSV de rejeitados, quando existir.
3. `docs/data-quality.md`: regras e limitações conhecidas.
4. `docs/data-inventory.md`: caminhos, período coberto e checksums dos downloads atuais.

Para Glasnevin, há mais de uma linha em certas datas. A regra provisória mantém a linha com mais campos preenchidos; em empate, mantém a primeira ocorrência. As outras linhas são preservadas no arquivo de rejeitados. Campos meteorológicos vazios continuam vazios: não são substituídos por zero. No EirGrid, o serial de data/hora e o offset GMT permanecem separados; não se presume conversão para UTC.

`transform-raw` regrava os CSVs processados e os resumos de qualidade correspondentes, mas não altera `data/raw/`. Ao aprender ou experimentar, compare as saídas com os manifestos e revise a regra antes de tratar os dados como definitivos.

## 4. PostgreSQL local com Docker (opcional)

Esta etapa é separada da extração e transformação. Use-a quando quiser aprender a persistir as saídas em tabelas SQL.

1. Instale e abra Docker Desktop; confirme que o engine está funcionando com `docker info`.
2. Crie suas configurações locais e escolha uma senha própria:

   ```powershell
   Copy-Item .env.example .env
   notepad .env
   ```

   Substitua `replace-with-a-local-password` tanto em `POSTGRES_PASSWORD` quanto na senha da `DATABASE_URL`. O arquivo `.env` é ignorado pelo Git; não compartilhe nem faça commit dele.

3. Inicie o serviço PostgreSQL e espere ficar saudável:

   ```powershell
   docker compose up -d
   docker compose ps
   ```

4. Aplique os scripts de `sql/ddl/` e `sql/analytics/`, depois carregue os CSVs processados:

   ```powershell
   $env:PYTHONPATH = "src"
   python -m energy_intel db-init
   python -m energy_intel load-processed --source cso_mec02
   # ou, depois de conferir as cinco fontes:
   python -m energy_intel load-processed
   ```

O loader em `src/energy_intel/load/postgres.py` usa `DATABASE_URL` do ambiente ou de `.env`, cria uma execução identificada e faz upsert pelas chaves de negócio. Para parar o banco sem apagar seu volume, rode `docker compose stop`. `docker compose down` remove o container, mas mantém o volume; não remova o volume se quiser conservar o banco local.

## 5. Como entender e modificar o pipeline

Uma boa sequência de estudo é:

1. Leia este guia e `docs/data-sources-and-licences.md` para entender os dados e suas condições.
2. Abra um adaptador pequeno, como `src/energy_intel/extract/cso_mec02.py`, e acompanhe URL → validação → arquivo bruto → manifesto.
3. Leia `transform_jsonstat` em `src/energy_intel/transform/standardize.py` e compare uma linha do JSON original com uma linha do CSV.
4. Leia `_finish` no mesmo módulo para ver como duplicatas e relatórios de qualidade são gerados.
5. Execute uma fonte por vez, examine `quality.json` e os rejeitados, e só então faça a carga opcional no PostgreSQL.

O fluxo executável fica em `src/energy_intel/cli.py`; os comandos SQL ficam em `sql/`. Para um novo conjunto de dados, registre fonte, URL, formato, licença, atribuição, unidade, geografia, frequência e chave de negócio antes de escrever o adaptador. Preserve primeiro o original, depois transforme em uma saída reproduzível e documente as decisões de limpeza.

## Comandos úteis

```powershell
python -m energy_intel --help
docker compose ps
docker compose logs postgres
```

Consulte também o [runbook operacional](pipeline-runbook.md), o [dicionário de dados](data-dictionary.md) e a [metodologia e limitações](methodology-and-limitations.md).
