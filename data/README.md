# data/

| Pasta | Conteúdo | Vai para o Git? |
|---|---|---|
| `raw/` | os 9 CSVs originais do Olist | **não** (`.gitignore`) |
| `processed/` | saídas do `ml/prepare_data.py` (parquet + centroides) | **não**: tem IDs originais (bruto) e dados pseudonimizados |
| `download_data.py` | obtém os CSVs e confere o SHA-256 | sim |

## Como obter os dados

```bash
# 1) a partir de uma pasta local (extrato dos professores ou zip do Kaggle extraído)
python data/download_data.py --de "C:/Users/voce/Downloads/archive"

# 2) pela API do Kaggle (pip install kaggle + token em ~/.kaggle/kaggle.json)
python data/download_data.py --kaggle

# só conferir o que já está em data/raw/
python data/download_data.py
```

O script compara cada arquivo com o hash registrado em `reports/linhagem_dados.json`. Se aparecer
`DIFERENTE`, vocês estão com outra versão da base, e os números da documentação podem mudar.

## Fonte e licença

Olist; André Sionek. *Brazilian E-Commerce Public Dataset by Olist*. Kaggle, 2018.
<https://www.kaggle.com/datasets/olistbr/brazilian-ecommerce>, licença
[CC BY-NC-SA 4.0](https://creativecommons.org/licenses/by-nc-sa/4.0/): uso não comercial, com
atribuição, e obras derivadas sob a mesma licença.
