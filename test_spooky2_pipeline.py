import os
import unittest
from spooky_processor_2207 import read_tsv_file, process_accession

class TestSpooky2Pipeline(unittest.TestCase):
    TSV_PATH = os.path.expanduser("~/Téléchargements/TSV/uniprotkb_Schistosoma_all.list.tsv")


    def test_all_blast_approx_low_uncertainty(self):
        accessions = read_tsv_file(self.TSV_PATH, include_gca=True)
        failed = []
        too_high = []
        for row in accessions:
            line_mw, _ = process_accession(row, {"include_resonance": False})
            if line_mw is None:
                failed.append(row["Assembly Accession"])
                continue
            # Cherche l'incertitude
            try:
                # Extrait le % incertitude
                incert = float(line_mw[3].split("Uncertainty=±")[1].split("%")[0])
                acc = row["Assembly Accession"]
                # Pour BLAST Approx, doit être <0.05%
                if "BLAST Approx" in line_mw[0] and incert > 0.05:
                    too_high.append((acc, incert))
            except Exception:
                continue
        print(f"\nAccessions échouées: {failed}")
        print(f"\nAccessions BLAST Approx avec incertitude trop élevée: {too_high}")
        # Test échoue s'il y a des erreurs
        self.assertEqual(len(failed), 0, f"Des accessions ont échoué: {failed}")
        self.assertEqual(len(too_high), 0, f"Certaines incertitudes BLAST Approx sont trop élevées: {too_high}")

if __name__ == "__main__":
    unittest.main()
