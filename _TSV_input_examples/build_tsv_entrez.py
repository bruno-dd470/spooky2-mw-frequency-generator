
from Bio import Entrez, SeqIO
import pandas as pd

Entrez.email = "your.email@example.com"  # Remplace par ton adresse e-mail
Entrez.api_key = None  # Facultatif : ta clé API NCBI

def fetch_summary_from_ncbi(accession):
    try:
        handle = Entrez.efetch(db="nucleotide", id=accession, rettype="gb", retmode="text")
        record = SeqIO.read(handle, "genbank")
        handle.close()

        organism = record.annotations.get("organism", "Unknown")
        definition = record.description
        return {"Organism Name": organism, "Sequence Name": definition, "Accession": accession}
    except Exception as e:
        print(f"Erreur pour {accession} : {e}")
        return None

def main(input_file, output_file):
    with open(input_file, "r") as f:
        accessions = [line.strip() for line in f if line.strip()]

    records = []
    for acc in accessions:
        print(f"🔎 Récupération de {acc}...")
        summary = fetch_summary_from_ncbi(acc)
        if summary:
            records.append(summary)

    df = pd.DataFrame(records)
    df.to_csv(output_file, sep="\t", index=False)
    print(f"\n✅ TSV généré : {output_file}")

if __name__ == "__main__":
    import sys
    if len(sys.argv) != 3:
        print("Usage : python build_tsv_entrez.py liste.txt sortie.tsv")
    else:
        main(sys.argv[1], sys.argv[2])
