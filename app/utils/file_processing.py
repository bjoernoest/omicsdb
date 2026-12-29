from flask import Blueprint, render_template, Response, request, flash, redirect, jsonify, url_for
from app import celery
import requests
import xml.etree.ElementTree as ET

from subprocess import Popen, PIPE
import subprocess
from app.models import expressioninfo, expression, Ontology, align, bulk, Species, Domain, Gene, Ortholog, Pathway, api_query, Files, Gene_n,  data_upload
import datetime
import pandas as pd
import glob

from scipy.cluster.hierarchy import dendrogram, linkage

from matplotlib import pyplot as plt


def threshold_mat(mat, threshold, out):
    gene_list = list(mat.index)
    i, j = np.where(abs(mat) > threshold)
    pairs = np.array(list(set(map(lambda l: tuple(sorted(l)), zip(i, j)))))
    # "source","target","value"]
    if out == "list":
        tmp = []
        for i in pairs:
            i, j = gene_list[i[0]], gene_list[i[1]]
            tmp.append({"source": i.upper(), "target": j.upper(), "value": mat[i][j]})
    if out == "dict":
        tmp = defaultdict(dict)
        for i in pairs:
            i, j = gene_list[i[0]], gene_list[i[1]]
            tmp[(i.upper(), j.upper())] = mat[i][j]
    return tmp


def corration(exp_file, threshold):
    df = pd.read_csv(exp_file, sep='\t', index_col=0)
    df = df.T.corr()
    edgelist = threshold_mat(df, threshold, "list")
    return edgelist


@celery.task(bind=True)
def task_run_multiqc(self, tax_id=None):
    try:
        subprocess.call(['multiqc', '-f', '-o', basedir+str(tax_id), basedir+str(tax_id)])
        Files().add_file(tax_id, 'auto',  str(datetime.datetime.now()), 'MultiQC',
                         basedir+'/'+str(tax_id)+'multiqc_report.html', 'multiqc_report.html')
        # Files().add_file()
        flash('Started multiqc', 'success')
    except:
        flash('Failed multiqc', 'success')


@celery.task()
def task_create_tabix(gff_file):
    try:
        sorted_file = gff_file+'.sorted'
        print("test_1")
        #subprocess.call(['touch', sorted_file])
        #f = open(sorted_file, "w")

        # $ sort -k1V -k2n -k3n example.bed | bgzip > example.bed.gz
        print("test_22")
        print(gff_file)
        print(sorted_file)
        print("test_22")
        #subprocess.call(['gunzip',gff_file+'.gz'], stdout=f)

        my_cmd = ['gt', 'gff3', '-sortlines', '-tidy', '-retainids',
                  '-addids', 'no', '-checkids', 'yes', gff_file+'.gz']
        with open(sorted_file, "w") as outfile:
            subprocess.run(my_cmd, stdout=outfile)
            # f.close()
        print("test_3")
        #subprocess.call(['gt','gff3','-sortlines','-tidy','-retainids','-addids', 'no','-checkids','yes', url, ], stdout=f)
        subprocess.call(['bgzip', sorted_file])
        print("test_4")
        subprocess.call(['tabix', '-p', 'gff', sorted_file+'.gz'])
        print("test_5")
        # subprocess.call(['rm',sorted_file])
        # File().add
        flash('Tabix index created successful'+gff_file, 'success')

    except OSError as e:
        flash(e, 'error')


@celery.task(bind=True)
def task_merge_files(self, *arg):
    tax_id = arg[0]
    # os.chdir("/home/oesthans/Documents/omicsdb/app/static/species/63459/SRA/")
    template = "/var/www/s3/species/{}/"
    basedir = template.format(tax_id)

    extension = 'tsv'
    all_filenames = [i for i in glob.glob(basedir+'SRA/*/abundance.{}'.format(extension))]
    # combine all files in the list
    combined_csv = pd.concat([pd.read_csv(f, sep="\t", usecols=[0, 4], header=0, names=[
                             '-', f.split('/')[-2]], index_col=0) for f in all_filenames], axis=1)
    # export to csv

    df = combined_csv[combined_csv.var(1) > 50].T

    df.to_csv(basedir+str(tax_id)+"_merged.exp", index=False, encoding='utf-8-sig')

    Files().add_file(tax_id, "AUTO",  str(datetime.datetime.now()),
                     'MERGED_EXP', basedir,  str(tax_id)+"_merged.exp")

    print(combined_csv.shape)
    print(df.shape)
    Z = linkage(df, 'ward')

    # calculate full dendrogram
    plt.figure(figsize=(25, 10))
    plt.title('Hierarchical Clustering Dendrogram')
    plt.xlabel('sample index')
    plt.ylabel('distance')
    dendrogram(
        Z,
        leaf_rotation=90.,  # rotates the x axis labels
        leaf_font_size=8.,  # font size for the x axis labels
    )
    # plt.show()
    plt.savefig(basedir+str(tax_id)+'_dendrogram.pdf')
    Files().add_file(tax_id, "AUTO",  str(datetime.datetime.now()),
                     'Dendrogram', basedir,  str(tax_id)+"_dendrogram")


# Get metadata for each SRA file, adds some of it to Database, stores all as json
@celery.task(bind=True)
def task_get_metadata(self, tax_id):
    email = "your.email@example.org"
    template = 'https://eutils.ncbi.nlm.nih.gov/entrez/eutils/efetch.fcgi?db=sra&id={}&tool=my_tool&email={}'
    sample_data = []

    id_list = Species().sra_nometa(str(tax_id))[0]
    print(id_list)
    # return id_list
    from time import sleep
    for num in range(0, len(id_list)):
        sleep(1)
    # for num in range(0,5):

        if num % 50 == 0:
            Species().add_sra_data(sample_data)
            sample_data = []
            print(num)
        sample_id = id_list[num]
        temp = []
        # check if pickle file exists
        x = template.format(sample_id, email)
        response = requests.get(x)
        if response.status_code != 200:
            sleep(2)
        else:
            # check if response is 200, if not then sleep 2 seconds and continue
            with open('/var/www/s3/species/'+str(tax_id)+'/'+str(sample_id)+'.json', 'wb') as f:
                f.write(response.content)
            tree = ET.fromstring(response.content)
            data = XmlDictConfig(tree)["EXPERIMENT_PACKAGE"]
            # open with data as f:
        #        pickle.dump('app/static/pickle/',f)

            temp.append(sample_id)
            temp.append(data["EXPERIMENT"]["alias"])
            temp.append(data["EXPERIMENT"]["accession"])
            try:
                if data["EXPERIMENT"]["TITLE"] != None:
                    temp.append(data["EXPERIMENT"]["TITLE"])
                else:
                    temp.append("No title")
            except:
                temp.append("No title")
            try:
                temp.append(list(data["EXPERIMENT"]["DESIGN"]
                                 ["LIBRARY_DESCRIPTOR"]["LIBRARY_LAYOUT"].keys())[0])
            except:
                temp.append('Unknown layout')

            try:
                temp.append(data["STUDY"]["alias"])
            except:
                temp.append("STUDY_ALIAS")
            temp.append(data["STUDY"]["accession"])

            temp.append(data["STUDY"]["DESCRIPTOR"]["STUDY_TITLE"])
            temp.append(data["SAMPLE"]["alias"])
            temp.append(data["SAMPLE"]["accession"])
            try:
                temp.append(data["SAMPLE"]["SAMPLE_NAME"]["TAXON_ID"])
            except:
                temp.append("No tax_id")
            try:
                temp.append(data["SAMPLE"]["DESCRIPTION"])
            except:
                temp.append("No description")
            # data["SAMPLE"]["SAMPLE_NAME"]
            # if len(data["SAMPLE"]["SAMPLE_ATTRIBUTES"]["SAMPLE_ATTRIBUTE"])==1:
            # Replicate:3|isolate:field|ecotype:semi-winter|dev_stage:vegetative phase|geo_loc_name:China|tissue:leaves|BioSampleModel:Plant

            replicate, tissue, dev_stage = "NO_INFO", "NO_INFO", "NO_INFO"
            try:
                t = []
                for i in data["SAMPLE"]["SAMPLE_ATTRIBUTES"]["SAMPLE_ATTRIBUTE"]:
                    if i["TAG"].lower() == "replicate":
                        replicate = i["VALUE"]
                    elif i["TAG"] == "tissue":
                        tissue = i["VALUE"]
                    elif i["TAG"] == "dev_stage":
                        dev_stage = i["VALUE"]
                    else:
                        t.append(i["TAG"]+":"+i["VALUE"])
            except:
                t.append("FAIL_ATTRIBUTES")
            #    temp.append(data["SAMPLE"]["SAMPLE_ATTRIBUTES"]["SAMPLE_ATTRIBUTE"]["TAG"]+":"+data["SAMPLE"]["SAMPLE_ATTRIBUTES"]["SAMPLE_ATTRIBUTE"]["VALUE"] )
            temp.append(replicate)
            temp.append(tissue)
            temp.append(dev_stage)
            temp.append("|".join(t))
            files = []
            try:
                if 'SRAFiles' in data["RUN_SET"]["RUN"]:
                    if 'filename' in data["RUN_SET"]["RUN"]["SRAFiles"]["SRAFile"]:
                        files.append(data["RUN_SET"]["RUN"]["SRAFiles"]["SRAFile"]["filename"] +
                                     '|'+data["RUN_SET"]["RUN"]["SRAFiles"]["SRAFile"]["url"])
                    else:
                        files.append(data["RUN_SET"]["RUN"]["SRAFiles"]["SRAFile"][1]["filename"] +
                                     '|'+data["RUN_SET"]["RUN"]["SRAFiles"]["SRAFile"][1]["url"])
                else:
                    for i in data["RUN_SET"]["RUN"]:
                        if 'filename' in i["SRAFiles"]["SRAFile"]:
                            files.append(i["SRAFiles"]["SRAFile"]["filename"] +
                                         '|'+i["SRAFiles"]["SRAFile"]['url'])
                        else:
                            files.append(i["SRAFiles"]["SRAFile"][1]['filename'] +
                                         '|'+i["SRAFiles"]["SRAFile"][1]['url'])
            except:
                files.append('NO_FILE')
            temp.append(files)
            try:
                temp.append(data["EXPERIMENT"]["DESIGN"]["DESIGN_DESCRIPTION"])
            except:
                temp.append("NO EXPERIMENT DESIGN_DESCRIPTION")

            try:
                temp.append(data["EXPERIMENT"]["DESIGN"]["LIBRARY_DESCRIPTOR"]["LIBRARY_NAME"])
            except:
                temp.append("NO EXPERIMENT LIBRARY_NAME")

            try:
                temp.append(data["EXPERIMENT"]["DESIGN"]["LIBRARY_DESCRIPTOR"]["LIBRARY_STRATEGY"])
            except:
                temp.append("NO EXPERIMENT LIBRARY_STRATEGY")

            try:
                temp.append(data["EXPERIMENT"]["DESIGN"]["LIBRARY_DESCRIPTOR"]["LIBRARY_SOURCE"])
            except:
                temp.append("NO EXPERIMENT LIBRARY_SOURCE")

            try:
                temp.append(data["EXPERIMENT"]["DESIGN"]["LIBRARY_DESCRIPTOR"]["LIBRARY_SELECTION"])
            except:
                temp.append("NO EXPERIMENT LIBRARY_SELECTION")

            try:
                temp.append(data["RUN_SET"]["RUN"]['accession'])
            except:
                temp.append("NO_RUN")

            sample_data.append(temp)

    Species().add_sra_data(sample_data)
    #    flash('It worked', 'success')
    # except OSError as e:
    #    flash(e, 'error')

    # self.update_state(state='PROGRESS',
    #    meta={'current': i, 'total': total,
    #    'status': message})


def bgzip(filename):
    """Call bgzip to compress a file."""
    #subprocess.call(['/usr/bin/htslib-1.9/bgzip', ' -f', filename])
    subprocess.call(['bgzip', '-f', filename])


def tabix_index(filename,
                preset="gff", chrom=1, start=4, end=5, skip=0, comment="#"):
    """Call tabix to create an index for a bgzip-compressed file."""
    Popen(['tabix', '-p', preset, '-s', chrom, '-b', start, '-e', end,
           '-S', skip, '-c', comment])


def tabix_query(filename, chrom, start, end):
    """Call tabix and generate an array of strings for each line it returns."""
    query = '{}:{}-{}'.format(chrom, start, end)
    process = Popen(['tabix', '-f', filename, query], stdout=PIPE)
    for line in process.stdout:
        yield line.strip().split()


@celery.task
def task_create_kallistoindex(fasta_file, tax_id, user):
    try:
        # if fasta_file.endswith('.gz'):
        #    subprocess.call(['kallisto','index','-i',fasta_file+'.index',fasta_file+".gz"])
        # else:

        Files().add_file(tax_id, user,  str(datetime.datetime.now()),
                         'KALLISTO_INDEX', fasta_file+'.index',  fasta_file+'.index')

        flash('Kallisto index created successful'+fasta_file, 'success')
    except:
        x = ','.join([tax_id, user,  str(datetime.datetime.now()), 'KALLISTO_INDEX',
                      '/app/static/species/'+tax_id+'/'+fasta_file+'.index',  fasta_file+'.index'])

        flash('Something went wrong with kallisto'+x, 'error')


@celery.task
def task_create_faidx(fasta_file, type, tax_id):

    try:
        subprocess.call(['samtools', 'faidx', fasta_file+".gz"])
        Files().add_file_to_file(fasta_file, 'auto',  str(datetime.datetime.now()),
                                 type, fasta_file+'.gz.fai', fasta_file+'.gz.fai')

        flash('Fasta index created successful'+fasta_file, 'success')
    except OSError as e:
        flash('Something went wrong with samtools'+e, 'error')
        return str('e')


class XmlListConfig(list):
    def __init__(self, aList):
        for element in aList:
            if element:
                # treat like dict
                if len(element) == 1 or element[0].tag != element[1].tag:
                    self.append(XmlDictConfig(element))
                # treat like list
                elif element[0].tag == element[1].tag:
                    self.append(XmlListConfig(element))
            elif element.text:
                text = element.text.strip()
                if text:
                    self.append(text)


class XmlDictConfig(dict):
    '''
    Example usage:

    >>> tree = ElementTree.parse('your_file.xml')
    >>> root = tree.getroot()
    >>> xmldict = XmlDictConfig(root)

    Or, if you want to use an XML string:

    >>> root = ElementTree.XML(xml_string)
    >>> xmldict = XmlDictConfig(root)

    And then use xmldict for what it is... a dict.
    '''

    def __init__(self, parent_element):
        if parent_element.items():
            self.update(dict(parent_element.items()))
        for element in parent_element:
            if element:
                # treat like dict - we assume that if the first two tags
                # in a series are different, then they are all different.
                if len(element) == 1 or element[0].tag != element[1].tag:
                    aDict = XmlDictConfig(element)
                # treat like list - we assume that if the first two tags
                # in a series are the same, then the rest are the same.
                else:
                    # here, we put the list in dictionary; the key is the
                    # tag name the list elements all share in common, and
                    # the value is the list itself
                    aDict = {element[0].tag: XmlListConfig(element)}
                # if the tag has attributes, add those to the dict
                if element.items():
                    aDict.update(dict(element.items()))
                self.update({element.tag: aDict})
            # this assumes that if you've got an attribute in a tag,
            # you won't be having any text. This may or may not be a
            # good idea -- time will tell. It works for the way we are
            # currently doing XML configuration files...
            elif element.items():
                self.update({element.tag: dict(element.items())})
            # finally, if there are no child tags and no attributes, extract
            # the text
            else:
                self.update({element.tag: element.text})


@celery.task(bind=True)  # ,  queue='fileprocess')
# @data_app.route('/download_sra/<string:tax_id>/<string:f>')
def task_process_sra(self, *args):
    tax_id, f = str(args[0]), args[1]
    print(tax_id)
    print('F:'+f)
    filename = f + '.sra'
    output_sra = "/var/www/s3/"+tax_id+'/SRA/'
    #tmp_dir = 'app/static/tmp/'
    sra_dir = '/root/ncbi/public/sra/'
    fastq_dir = '/root/ncbi/public/fastq/'

    if not os.path.exists(output_sra+f+"/abundance.tsv"):
        #subprocess.call(["../kalli2.nf","--transcriptome", index,"--accession", f, "--output", output_sra])
        subprocess.call(["prefetch", f])
        subprocess.call(["fasterq-dump", "--skip-technical", "--split-3",
                         sra_dir+filename, "-o", f, "-O", fastq_dir])

        Species().processed_sra(f, tax_id, output_sra+f+"/abundance.tsv")

        #tax_id, user, date, prefix, path, filename
        subprocess.call(["mkdir", output_sra+f])
        print(output_sra+f)
        if os.path.exists(out_dir+f+'.fastq'):
            print("Running single", f)
            subprocess.call(["kallisto", "quant", "-i", index, "-o", output_sra+f, "--single", "-l", "200",
                             "-s", "30", "-b", "20", fastq_dir+f+".fastq &>", output_sra+f+"samplename_kallisto.log"])
            subprocess.call(["fastqc", out_dir+f+'fastq', "-o", output_sra])
            subprocess.call(['rm', '', sra_dir+f+'.sra'])
            subprocess.call(['rm', '', fastq_dir+f+'.fastq'])
            Files().add_file(tax_id, "auto",  str(datetime.datetime.now()),
                             'FastQC_Html', output_sra,  f+'.fastqc.html')
            Files().add_file(tax_id, "auto",  str(datetime.datetime.now()), 'FastQC_Zip', output_sra,  f+'.fastqc.zip')

        elif os.path.exists(out_dir+f+'_2.fastq'):
            print("running paired", f)
            subprocess.call(['kallisto', "quant", "-i", index, "-o", output_sra+f, "-b", "20", fastq_dir +
                             f+"_1.fastq", fastq_dir+f+"_2.fastq &>", output_sra+f+"samplename_kallisto.log"])
            subprocess.call(["fastqc", out_dir+f+'_1.fastq',
                             out_dir+f+'_2.fastq', "-o", output_sra])
            subprocess.call(['rm', '', sra_dir+f+'.sra'])
            subprocess.call(['rm', '', fastq_dir+f+'_1.fastq'])
            subprocess.call(['rm', '', fastq_dir+f+'_2.fastq'])

            Files().add_file(tax_id, "afuto",  str(datetime.datetime.now()),
                             'FastQC_Html', output_sra,  f+'_1.fastqc.html')
            Files().add_file(tax_id, "auto",  str(datetime.datetime.now()),
                             'FastQC_Zip', output_sra,  f+'_1.fastqc.zip')
            Files().add_file(tax_id, "auto",  str(datetime.datetime.now()),
                             'FastQC_Html', output_sra,  f+'_2.fastqc.html')
            Files().add_file(tax_id, "auto",  str(datetime.datetime.now()),
                             'FastQC_Zip', output_sra,  f+'_2.fastqc.zip')
            return 'ok'
    else:
        print("Already processed")
        v = open('done.txt', 'a+')
        v.write(output_sra+f+'.fastq.gz\n')
        v.close()

# Get all SRA ids
@celery.task(bind=True)
def task_get_sra_id(self, *arg):
    test = arg[0]
    tax_id, name = arg[0], arg[1]
    template = 'https://eutils.ncbi.nlm.nih.gov/entrez/eutils/esearch.fcgi?db=SRA&term=("{}"[orgn:__txid{}] ) AND ("illumina"[Platform]) AND ("rna seq"[Strategy]) AND ("transcriptomic"[Source])&retmax=100000'
    x = template.format(name, tax_id)
    response = requests.get(x)
    tree = ET.fromstring(response.content)
    tree[0].text
    id_list = []
    for child in tree[3]:
        id_list.append(child.text)
    Species().add_sra_id(tax_id, id_list)

#  get start and stop positions for a gene from GFF file, and store them in the database


def get_positions(tax_id):
    in_file = "/home/oesthans/Documents/omicsdb/app/static/species/3055/3055_gff_Creinhardtii_281_v5.5.gene.gff3.gz"
    with gzip.open(in_file, 'rb') as f:
        file_content = f.readlines()
    tmp = []
    for i in file_content:
        i = i.decode("utf-8")
        if '#' not in i:
            i = i.strip().split("\t")
            if i[2] == 'mRNA':
                print(i)
                tmp.append([i[8].split(";")[1].split("Name=")[1], i[3], i[4]])

    neo4j_db = driver.session()

    query = """ UNWIND $batch as row
                MATCH (g:gene {species: $tax_id}) where g.transcriptName = row[0]
                SET g.start = row[1]
                SET g.stop = row[2]
                """
    neo4j_db.run(query, tax_id=3055, batch=tmp)
    neo4j_db.close()


def upload_interproscan(file):
    data = pd.read_csv(file)

    neo4j_db = driver.session()

    query = """ UNWIND $batch as row
                MATCH (g:gene {species: $tax_id}) where g.transcriptName = row[0]
                SET g.start = row[1]
                SET g.stop = row[2]
                """
    neo4j_db.run(query, tax_id=3055, batch=tmp)
    neo4j_db.close()
