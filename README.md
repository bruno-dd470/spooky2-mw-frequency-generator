# Spooky² MW and Resonance Frequency Generator from NCBI and UNIPROT Genomic Databases

## Foreword

The DNA database in Spooky² calculates frequencies based on the resonance of DNA strands, modeled as an analogy to a vibrating guitar string. These frequencies reflect the mechanical or harmonic vibration of the DNA sequence.

In contrast, MW (molecular weight) frequencies are derived from an entirely different assumption. The clearest evidence of this difference lies in how frequency behaves with respect to mass: in resonance models, frequency decreases as mass increases—just as a large, heavy cello produces lower tones than a small, light violin.

However, MW frequencies behave oppositely: they increase with mass. In this case, the frequency represents the mass potential energy, assuming it were to encounter its antimatter counterpart. According to Einstein’s equation E=mc², both would annihilate and release that amount of radiating energy as E=hν (Quantum mechanics), where h is the Planck constant and ν (Greek letter "nu") the frequency.

Thence equating E from both equations, E=mc²=hν, we get ν=mc²/h. The "MW to Hz factor" in the System tab is thus K = c²/h so that ν=mc²/h = Km. This is the principle used by Spooky² when converting mass to frequency using the "MW to Hz factor" found in the System tab.

Those MW frequencies are immensely high — far beyond what Spooky² can generate directly. Therefore, subharmonics are used instead. At this point, the user must choose a subharmonic type from the available options (octave, Fibonacci, etc.), or enter a custom subharmonic pattern of his own.

This program provides both Resonance and MW program lines suited for the Spooky² generator.

---

## Purpose

This program allows the user to build a Spooky² database from genomic information downloaded from NCBI (American National Center for Biotechnology Information) and UNIPROT (the Swiss Universal Protein Knowledgebase in 2025).

1. **Retrieve the accessions** (= genomic addresses) from NCBI and UNIPROT as a TSV (Tab-Separated Values) input file.
2. **Process the input**: The program digs NCBI and UNIPROT and produces a CSV (Comma-Separated Value) output file formatted as a Spooky² database.

The program can output 2 types of CSV files:
- MW frequencies (always created)
- Resonance frequencies (optional)

Uncertainty calculations enable the user to assess the relevance of the figures used for rifing. MW frequencies are much more accurate than resonance frequencies (by a factor 100 in the given example). This uncertainty value is shown as freq. wobble% or BFB init. step size%. This value (twice the formal ±xxx% uncertainty) can be used directly on the "Settings tab" or on the "Control tab" as the Biofeedback initial step size %.

---

## Instructions

### Input files

This program takes **4 types of TSV files as input**: genomic and nucleotide, proteins from NCBI and from UNIPROT 
These can be downloaded from:
- [Genomic TSV]		(https://www.ncbi.nlm.nih.gov/datasets/genome/)
- [Nucleotide TSV]	(https://www.ncbi.nlm.nih.gov/nuccore/)
- [Protein TSV] 	(https://www.ncbi.nlm.nih.gov/protein/)		from NCBI
- [Protein TSV]		(https://www.uniprot.org/uniprotkb)		from UNIPROT

Those files can be very small (less than 5 entries) or huge (thousands of entries). 
AI assistance is recommended to tailor NCBI and UNIPROT queries.

#### Genomic TSV

- Included genomes can be either GCF or GCA.
  - **GCA:** Genome Assembly - Archive (archived, often preliminary/incomplete)
  - **GCF:** Genome Assembly - RefSeq (curated, high-quality reference)
- Use the option `--include-gca` if only GCA are available.

#### Nucleotide TSV

- GCF/GCA distinction doesn't apply.

#### Protein TSV

Proteins are composed of chains of amino acids (aa), and each protein is encoded by a gene's Coding Sequence (CDS) — a specific stretch of DNA made up of the four bases: cytosine (c), thymine (t), adenine (a), and guanine (g).

For Spooky² treatments, it’s not the protein’s own mass that matters, but the mass frequency calculated from its **CDS sequence** ("ctag mass frequency"). This means the DNA code used to build the protein is what’s relevant for generating frequencies.

When you provide a Protein TSV file, the program will try to retrieve the exact CDS for each protein entry.  
- **If the CDS exists:** The program uses it directly to calculate the ctag mass frequency.
- **If the CDS is not available:** The program will estimate the ctag mass frequency by analyzing the protein’s amino acid sequence. It does this using a built-in "**simplified BLAST**" algorithm, which reconstructs the likely DNA sequence by mapping the 20 amino acids to their possible codons (out of the 64 possible DNA codons), and calculates the average mass accordingly.

In summary:  
- The program always produces a relevant mass frequency for Spooky², whether the true gene sequence is available or needs to be reconstructed from the protein’s amino acid chain.

---

### Output CSV example

MW nucleotide program line:
```
"AJ422079.1 | Bartonella grahamii cryptic plasmid pBRG1|  Nucleotide| Unknown|  linear",CUST,,"GC%=40.55%| N%=0| Da/nt=308.62782| nt=2725| MW freq. wobble% or BFB init. step size% 0.0154%",M841010.8,,,180
```
Resonance genomic program line:
```
"DNA PV051167.1 | Human papillomavirus 16 isolate #091 complete genome",CUST,,"GC%=36.59% | N=0 | Da/nt=309.32223 | nt=7906 | MW uncertainty ±0.01%",M2445501.6,,,180
```
MW protein program line:
```
"PROTEIN NP_295305 | BLAST Approx | hypothetical protein DR_1582 [Deinococcus radiodurans R1] | Deinococcus radiodurans R1",CUST,,"Da/nt=311.12981 | nt=267 | Uncertainty=±0.01%",M83071.66,,,180
```

Spooky² output CSV program line structure:
1. **Genome Identification:** A unique and detailed descriptor from the NCBI database. "CUST" indicates entry belongs to the Spooky² CUSTOM database.
2. **Genome Informational Data:** GC%, N%, Da/nt, uncertainty % (directly usable in Spooky²).
3. **Genome Functional Data for Spooky²:** MW in Dalton, DNA strand length, program duration.

---

## Example TSV Files

This folder contains sample TSV files for testing and illustrating the input format for SpookyProcessor.

- These files are real-world examples from NCBI or UNIPROT
- Use them to quickly test or demo the tool.
- For custom or large datasets, download directly from NCBI and UNIPROT

Download the provided .tsv files in the _TSV_examples/ folder for testing.
Select small files at first to get used to the process.

Feel free to contribute more minimal or interesting examples!
---

## NCBI Registration

Create a free account and API key at [NCBI](https://account.ncbi.nlm.nih.gov/).

At first use, the program will ask for your email and API key.

```python
# NCBI configuration
Entrez.email = "your_email"  # Replace with your email
Entrez.api_key = "your_api_key"  # Replace with your API key
```

---

## Input Information & Options

On launch, the program prompts for:
- Email and API key
- Input TSV file
- Output directory
- Whether to include resonance frequencies
- Whether to include GCA genomes (if genomic TSV)
- Max-workers (default: 4)

---

## Compilation and Executable Generation

### 1. Prerequisites

- Python 3.x (recommended: 3.8+)
- pip (Python package manager)
- [PyInstaller](https://pyinstaller.org/) or other packaging tool, if used

### 2. Install Dependencies

```bash
pip install -r requirements.txt
```

### 3. Compile the Executable

```bash
python compile.py
```
> Adjust the path and options as needed.

### 4. Result

The executable will be generated in the `dist/` directory:
- Windows: `dist/SpookyProcessor.exe`
- Linux/MacOS: `dist/SpookyProcessor`

### 5. Notes

- Do **not** version generated files (`build/`, `dist/`, etc.) on GitHub.
- Modify paths and options according to your project structure.

---

## Quick Start

1. Download the sample TSV files.
2. Run the program, provide your NCBI credentials and select a TSV input.
3. Review the output CSV files.

---

## Troubleshooting & FAQ

If you encounter issues, please check:
- Python version (use at least 3.8)
- Dependencies installed (`requirements.txt`)
- API key and email entered correctly
- Antivirus exclusions for the executable

---

## 🔐 Code Signing Verification

The `SpookyProcessor.exe` file is digitally signed with a **free code-signing certificate** (Certum) to:
- ✅ Ensure authenticity (unmodified since compilation)
- ✅ Reduce antivirus false positives
- ✅ Provide traceability

### How to Verify the Signature

1. **Right-click** the .exe → *Properties* → *Digital Signatures* tab
2. **Command line**:
    ```powershell
    signtool verify /v /pa "SpookyProcessor.exe"
    ```
    *(Requires [Windows SDK](https://developer.microsoft.com/en-us/windows/downloads/windows-sdk/))*

#### If Security Warnings Appear

- If Windows/AV blocks execution:
  - Click *"More info"* → *"Run anyway"*
  - Add the file to antivirus exclusions

#### Technical Details

- **Certificate**: Certum Code-Signing Free (SHA256)
- **Timestamping**: DigiCert server (valid after certificate expiry)
- **Signing Command**:
    ```bash
    signtool sign /fd SHA256 /tr http://timestamp.digicert.com /f cert.pfx /p "PASSWORD" SpookyProcessor.exe
    ```

### ⚠️ Important Notes

- This certificate **does not guarantee bug-free code** but confirms the executable originates from our team.
- Connections to `ncbi.nlm.nih.gov` and `uniprot.org` are **legitimate** (scientific data downloads).


### 🚀 Troubleshooting `signtool` Errors

If `signtool` is not recognized:
1. **Locate the tool**: Typically in:
    ```
    C:\Program Files (x86)\Windows Kits\10\bin\<VERSION>\x64\signtool.exe
    ```
2. **Add to PATH** or use the full path:
    ```cmd
    "C:\...\signtool.exe" verify /v /pa "SpookyProcessor.exe"
    ```
3. **Reinstall SDK** if missing (enable "Signing Tools" in components).

