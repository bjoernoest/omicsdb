

@celery.task(bind=True)
def create_blast(self, *args):
    fasta, tax_id = str(args[0]), int(args[1])

    if tax_id == =None:
        subprocess.call([])
        subprocess.call(['makeblastdb', '-in', , '-title', 'All_Protein', '-dbtype', 'prot'])
        # CDS
        subprocess.call(['makeblastdb', '-in', , '-title', 'All_CDS', '-dbtype', 'nucl'])
    else:
        subprocess.call(['makeblastdb', '-in', , '-title', taxid+'_Protein', '-dbtype', 'prot'])
        # CDS
        subprocess.call(['makeblastdb', '-in', , '-title', taxid+'_CDS', '-dbtype', 'nucl'])

        # Pep
        subprocess.call(['makeblastdb', '-in', , '-title', taxid+'_Protein', '-dbtype', 'prot'])
        # CDS
        subprocess.call(['makeblastdb', '-in', , '-title', taxid+'_CDS', '-dbtype', 'nucl'])

        "cat taxon1.fasta taxon2.fasta taxon3.fasta > mydb.fasta"

    MERGE file()


@celery.task(bind=True)
def get_fasta(self, *args):
    tax_id = args[0]
    if tax_id == =None:

    return path_to_fasta


path_to_fasta = get_fasta(x)
create_blast(path_to_fasta)
