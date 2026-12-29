# Data sources and third-party terms

OmicsDB integrates data from the public resources below. This repository contains **code only**;
any data archive made from the OmicsDB database must respect these terms. Users of the software are responsible for the terms of the data they load or redistribute (see `COMMERCIAL-LICENSE.md`). "Status" records what
was verified when this file was written (December 2026) and should be re-checked before redistribution.

| Source | Used for | Terms found | Status |
|---|---|---|---|
| [BioGRID](https://thebiogrid.org) | physical and genetic interactions | MIT License, per the [BioGRID download repository](https://downloads.thebiogrid.org/File/LICENSE.txt) (file dated 2017); a data.gov catalogue record instead lists ODbL | Probably fine: BioGRID states MIT for all data, free for academic and commercial use; the ODbL entry looks like a stale third-party catalogue record. Keep the MIT notice, cite Stark et al. 2006 / Oughtred et al., and confirm with BioGRID for the version you redistribute |
| [eggNOG](http://eggnog5.embl.de) | ortholog groups, predicted GO terms | No data licence found (article licences differ from database terms) | **Unconfirmed**: ask EMBL before redistributing ortholog assignments |
| [InterPro](https://www.ebi.ac.uk/interpro/) / InterProScan | protein domains | Downloadable InterPro, Pfam, PRINTS and SFLD data: CC0 1.0; InterProScan code: Apache-2.0 ([docs](https://interpro-documentation.readthedocs.io/en/latest/license.html)) | OK for those databases; other member databases (e.g. PANTHER, PROSITE) were not checked |
| [UniProt](https://www.uniprot.org) | EC numbers, citing publications | CC BY 4.0 | OK with attribution |
| [Gene Ontology](https://geneontology.org/docs/go-citation-policy/) | ontology and annotations | CC BY 4.0; cite Ashburner 2000 and the current GO paper, and state the release | OK with attribution |
| [Ensembl / Ensembl Genomes](https://www.ebi.ac.uk/about/terms-of-use) | genomes, gene annotations (most species) | EMBL-EBI Terms of Use: no restriction beyond those of the data owners; attribution expected | OK with attribution (see below) |
| [SGD](https://www.yeastgenome.org) | *S. cerevisiae* annotation | CC BY 4.0 (SGD help page) | OK with attribution |
| [PomBase](https://www.pombase.org) | *S. pombe* annotation | CC BY 4.0 reported by secondary sources only | **Unverified**: check pombase.org |
| [PhytoPath](http://phytopath.ensembl.org) | protein sequences of 158 pathogens | EMBL-EBI terms assumed; no PhytoPath-specific data licence found | **Unverified** |
| ArrayExpress / BioStudies, SRA | public expression data | EMBL-EBI Terms of Use for the archive; datasets belong to their submitters | Not checked per dataset; cite accessions |
| eFG (transcription factors), NCBI Taxonomy | annotations | Not checked | **Unverified** |

## Software bundled in this repository

Bootstrap, jQuery, Cytoscape.js, clustergrammer, Font Awesome (CSS: MIT, fonts: SIL OFL 1.1) and similar
front-end libraries under `app/static` carry their own MIT/BSD/Apache-2.0 headers; dc.js and related libraries
are Apache-2.0. Keep those headers when redistributing. Footer images require the Freepik and Flaticon
attributions that the templates already contain.

Not bundled: Neo4j Community Edition (GPLv3, used through its official Docker image), BLAST+ (public domain).

The commercial "Metrico" Bootstrap theme that was once part of this repository's history was removed from this
public version.

## Attribution

Genome sequences, gene models and annotations for most species come from **Ensembl** and **Ensembl Genomes**
(EMBL-EBI), used under the [EMBL-EBI Terms of Use](https://www.ebi.ac.uk/about/terms-of-use). If you use
this data, please cite:

- Cunningham F, et al. Ensembl 2019. *Nucleic Acids Res.* 2019;47(D1):D745-D751. doi:10.1093/nar/gky1113
- Howe KL, et al. Ensembl Genomes 2020 - enabling non-vertebrate genomic research. *Nucleic Acids Res.*
  2020;48(D1):D689-D695. doi:10.1093/nar/gkz890

The site footer carries the same credit.
