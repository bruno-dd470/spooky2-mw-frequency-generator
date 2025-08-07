# Création du fichier Python build_tsv_from_accessions.py avec le contenu du script proposé

script_code = '''
import requests
import pandas as pd

def fetch_summary_from_togows(accession):
    url = f"https://togows.org/entry/nucleotide/{accession}/summary.json"
    try:
        response = requests.get(url)
        if response.status_code == 200:
            data = response.json()[0]
            organism = data.get("organism", "Unknown")
            definition = data.get("definition", "No description")
            return {"Organism Name": organism, "Sequence Name": definition, "Accession": accession}
        else:
            print(f"[{accession}] TogoWS returned {response.status_code}")
            return None
    except Exception as e:
        print(f"Erreur pour {accession} : {e}")
        return None

def main(input_file, output_file):
    with open(input_file, "r") as f:
        accessions = [line.strip() for line in f if line.strip()]

    records = []
    for acc in accessions:
        print(f"🔎 Récupération de {acc}...")
        summary = fetch_summary_from_togows(acc)
        if summary:
            records.append(summary)

    df = pd.DataFrame(records)
    df.to_csv(output_file, sep="\\t", index=False)
    print(f"\\n✅ TSV généré : {output_file}")

if __name__ == "__main__":
    import sys
    if len(sys.argv) != 3:
        print("Usage : python build_tsv_from_accessions.py liste.txt sortie.tsv")
    else:
        main(sys.argv[1], sys.argv[2])
'''

file_path = "/home/bruno_dd/build_tsv_from_accessions.py"
with open(file_path, "w") as f:
    f.write(script_code)

file_path

