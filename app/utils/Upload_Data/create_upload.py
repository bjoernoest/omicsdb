import os
from neo4j import GraphDatabase
import boto3
import subprocess
from datetime import datetime
session = boto3.session.Session()
client = session.client('s3',
                        region_name='fra1',
                        endpoint_url='https://fra1.digitaloceanspaces.com',
                        aws_access_key_id=os.environ['S3_KEY'],
                        aws_secret_access_key=os.environ['S3_SECRET'])


driver = GraphDatabase.driver(os.environ.get('NEO4J_URI', 'bolt://localhost:7687'), auth=(os.environ.get('NEO4J_USER', 'neo4j'), os.environ.get('NEO4J_PASSWORD', 'neo4j')))


def get_db():
    neo4j_db = driver.session()
    return neo4j_db


def upload_file(org_path, file_name, tax_id, file_prefix):
    client.upload_file(org_path+file_name,  # Path to local file
                       'omicsdb-1',  # Name of Space
                       tax_id+"/"+file_name)  # Name for remote file


def createSpecies(kingdom, tax_id):
    db = get_db()
    query = '''
    MATCH (k:kingdom) WHERE k.name = $kingdom
    MATCH (t:Taxonomy {tax_id: $tax_id })
    MATCH (x:Stats {type:"biological_process"})
    MERGE (n:Species {tax_id: $tax_id })
    SET n.kingdom = $kingdom
    set n.genome_version  = "Not defined"
    SET n.name = t.name
    set n.total_transcripts = 0
    MERGE (n)-[:IS_A]-(k)
    MERGE (n)-[:stat_info {value:0}]-(x)
    '''
    db.run(query, kingdom=kingdom, tax_id=tax_id)


def add_file(tax_id, user, date, prefix, path, filename):
    db = get_db()
    query = """
        MATCH (s:Species {tax_id: $tax_id })
        MERGE (f:File {user: $user,type:$prefix, filename: $filename })
        SET f.date = $date
        SET f.path = $path
        MERGE (s)-[:HAS_FILE {type:$prefix}]-(f)
        """
    data = db.run(query, tax_id=str(tax_id), user=user, path=path,
                  date=date, filename=filename, prefix=prefix)


def add_file_to_file(org_filename, user, date, prefix, path, filename):
    db = get_db()
    query = """        
        MATCH (s:File {filename: $org_filename })
        MERGE (f:File {filename: $filename, user: $user,type: $prefix, path:$path })
        SET f.date = $date
        SET f.path = $path
        MERGE (s)-[:HAS_FILE {type:$prefix} ]-(f)
        """
    data = db.run(query, org_filename=org_filename, user=user, path=path,
                  date=date, filename=filename, prefix=prefix)
    db.close()


# tax_id = "39947" rice
tax_id = "34305"

tax_id = "3486"

path = "/home/oesthans/Documents/"+tax_id+"/"
genome = "maskedCascadePrimary.fasta"
gff = "maskedCascadePrimary.genes.gff"


#genome = "Lotusjaponicus_MG20_v3.0_genome.fa"
#gff = "Lotusjaponicus_MG20_v3.0_annotations.gff3"

name = "_".join(gff.split(".")[0].split("_")[1:])
bucket_name = "omicsdb-1"

#folder_name = "name/ofyour/folders"

# Create species
createSpecies("Fungi", tax_id)
client.put_object(Bucket="omicsdb-1", Key=(tax_id+'/'))
client.put_object(Bucket="omicsdb-1", Key=(tax_id+'/SRA/'))

# Create files
subprocess.call(["gffread", path+gff, "-g", path+genome, "-w", path+tax_id+"_transcripts_" +
                 name+".fa", "-x", path+tax_id+"_cds_"+name+".fa", "-y", path+tax_id+"_peptide_"+name+".fa"])

transcript = path+tax_id+"_transcripts_"+name+".fa"
tmp = []
file = open(transcript)
for i in file:
    if ":" in i:
        tmp.append(">"+i.split(":")[1].strip())
    else:
        tmp.append(i.strip())
v = open(transcript, "w")
v.write("\n".join(tmp))
v.close()


cds = path+tax_id+"_cds_"+name+".fa"
tmp = []
file = open(cds)
for i in file:
    if ":" in i:
        tmp.append(">"+i.split(":")[1].strip())
    else:
        tmp.append(i.strip())
v = open(cds, "w")
v.write("\n".join(tmp))
v.close()

peptide = path+tax_id+"_peptide_"+name+".fa"
tmp = []
file = open(peptide)
for i in file:
    if ":" in i:
        tmp.append(">"+i.split(":")[1].strip())
    else:
        tmp.append(i.strip())
v = open(peptide, "w")
v.write("\n".join(tmp))
v.close()


# your logic goes right herewith :


subprocess.call(["bgzip", path+tax_id+"_transcripts_"+name+".fa"])
subprocess.call(['samtools', 'faidx', path+tax_id+"_transcripts_"+name+".fa.gz"])


subprocess.call(["bgzip", path+tax_id+"_cds_"+name+".fa"])
subprocess.call(['samtools', 'faidx', path+tax_id+"_cds_"+name+".fa.gz"])

subprocess.call(["bgzip", path+tax_id+"_peptide_"+name+".fa"])
subprocess.call(['samtools', 'faidx', path+tax_id+"_peptide_"+name+".fa.gz"])


subprocess.call(["bgzip", path+genome])
subprocess.call(['samtools', 'faidx', path+genome+".gz"])


sorted_file = path+gff+'.sorted'

my_cmd = ['gt', 'gff3', '-sortlines', '-tidy', '-retainids',
          '-addids', 'no', '-checkids', 'yes', path+gff]
with open(sorted_file, "w") as outfile:
    subprocess.run(my_cmd, stdout=outfile)

subprocess.call(["bgzip", sorted_file])
subprocess.call(['tabix', '-p', 'gff', sorted_file+".gz"])

upload_file(path, gff+'.sorted.gz', tax_id, "gff")
add_file(tax_id, "auto", datetime.now(), "gff", tax_id, gff+'.sorted.gz')

add_file(tax_id, "auto", datetime.now(), "gff", tax_id, gff+".sorted.gz")
upload_file(path, gff+".sorted.gz.tbi", tax_id, "tabix")


# Create indexes
# subprocess.call([start interpro annotation])
# start ortholog

# upload data to neo4j


# Kallisto index
# upload_file(path, "transcripts_"+name+".fa", tax_id, "KALLISTO_INDEX"):
tax_id = str(tax_id)
upload_file(path, str(tax_id)+"_transcripts_"+name+".fa.gz", tax_id, "cdna")
add_file(tax_id, "auto", datetime.now(), "transcript",
         tax_id, str(tax_id)+"_transcripts_"+name+".fa.gz")
upload_file(path, str(tax_id)+"_transcripts_"+name+".fa.gz.fai", tax_id, "faidx")
add_file_to_file(str(tax_id)+"_transcripts_"+name+".fa.gz", "auto", datetime.now(),
                 "faidx", tax_id, str(tax_id)+"_transcripts_"+name+".fa.gz.fai")


# faidx index
upload_file(path, str(tax_id)+"_cds_"+name+".fa.gz", tax_id, "cds")
add_file(tax_id, "auto", datetime.now(), "cds", tax_id, str(tax_id)+"_cds_"+name+".fa.gz")
upload_file(path, str(tax_id)+"_cds_"+name+".fa.gz.fai", tax_id, "faidx")
add_file_to_file(str(tax_id)+"_cds_"+name+".fa.gz", "auto", datetime.now(),
                 "faidx", tax_id, str(tax_id)+"_cds_"+name+".fa.gz.fai")


upload_file(path, str(tax_id)+"_peptide_"+name+".fa.gz", tax_id, "peptide")
add_file(tax_id, "auto", datetime.now(), "peptide", tax_id, str(tax_id)+"_peptide_"+name+".fa.gz")
upload_file(path, str(tax_id)+"_peptide_"+name+".fa.gz.fai", tax_id, "faidx")
add_file_to_file(str(tax_id)+"_peptide_"+name+".fa.gz", "auto", datetime.now(),
                 "faidx", tax_id, str(tax_id)+"_peptide_"+name+".fa.gz.fai")


upload_file(path, genome+".gz", tax_id, "genome")
add_file(tax_id, "auto", datetime.now(), "genome", tax_id, str(tax_id)+"_"+genome+".gz")
upload_file(path, genome+".fai", tax_id, "faidx")
add_file_to_file(genome+".fa.fai", "auto", datetime.now(), "tabix", tax_id, genome+".fa.fai")


subprocess.call(['kallisto', 'index', path+tax_id+"_transcripts_"+name+".fa.gz",
                 "-i", path+str(tax_id)+"_transcripts_"+name+".fa.index"])
upload_file(path, str(tax_id)+"_transcripts_"+name+".fa.index", tax_id, "KALLISTO_INDEX")
add_file(str(tax_id), "auto", datetime.now(), "KALLISTO_INDEX",
         tax_id, str(tax_id)+"_transcripts_"+name+".fa.index")
add_file_to_file(str(tax_id)+"_transcripts_"+name+".fa.gz", "auto", datetime.now(),
                 "KALLISTO_INDEX", tax_id, str(tax_id)+"_transcripts_"+name+".fa.gz.fai")


# https://github.com/Mashoud123/Python3-DigitalOcean-Spaces-Manager-v2-Advanced
