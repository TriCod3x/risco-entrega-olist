"""Obtém os CSVs do Olist em data/raw/ e confere a integridade (SHA-256).

Os dados NÃO ficam no Git (licença CC BY-NC-SA 4.0 + boa prática de não versionar dados).
Três formas de obter, nesta ordem:

  1) python data/download_data.py --de "C:/caminho/da/pasta/com/os/csvs"
     (copia o extrato entregue pelos professores ou o zip do Kaggle já extraído)
  2) python data/download_data.py --kaggle
     (precisa de `pip install kaggle` e do token em ~/.kaggle/kaggle.json)
  3) download manual em https://www.kaggle.com/datasets/olistbr/brazilian-ecommerce
     e extrair os 9 CSVs em data/raw/

Depois de obter, o script compara o SHA-256 de cada arquivo com reports/linhagem_dados.json
(a versão com que o modelo foi treinado). Divergência = outra versão da base.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import shutil
import subprocess
import sys
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[1]
RAW = RAIZ / "data" / "raw"
MANIFESTO = RAIZ / "reports" / "linhagem_dados.json"
KAGGLE_DATASET = "olistbr/brazilian-ecommerce"


def sha256(p: Path) -> str:
    h = hashlib.sha256()
    with open(p, "rb") as f:
        for b in iter(lambda: f.read(1 << 20), b""):
            h.update(b)
    return h.hexdigest()


def conferir() -> bool:
    if not MANIFESTO.exists():
        print("Sem manifesto de linhagem; pulando conferência.")
        return True
    esperado = json.loads(MANIFESTO.read_text(encoding="utf-8"))["entradas"]
    ok = True
    for arq, h in esperado.items():
        p = RAW / arq
        if not p.exists():
            print(f"  FALTA      {arq}")
            ok = False
        elif sha256(p) != h:
            print(f"  DIFERENTE  {arq}  (outra versão da base)")
            ok = False
        else:
            print(f"  ok         {arq}")
    return ok


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    g = ap.add_mutually_exclusive_group()
    g.add_argument("--de", type=Path, help="pasta local com os 9 CSVs")
    g.add_argument("--kaggle", action="store_true", help="baixar pela API do Kaggle")
    a = ap.parse_args()
    RAW.mkdir(parents=True, exist_ok=True)

    if a.de:
        for csv in sorted(a.de.glob("*.csv")):
            shutil.copy2(csv, RAW / csv.name)
            print("copiado", csv.name)
    elif a.kaggle:
        subprocess.run(["kaggle", "datasets", "download", "-d", KAGGLE_DATASET, "-p", str(RAW), "--unzip"], check=True)

    print("Conferindo integridade em", RAW)
    sys.exit(0 if conferir() else 1)


if __name__ == "__main__":
    main()
