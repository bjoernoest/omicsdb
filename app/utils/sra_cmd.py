import os
#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Created on Sun May 31 09:56:20 2020

@author: oesthans
"""

#!/usr/bin/python3

from neo4j import GraphDatabase
import sys
import getopt
from celery import Celery

celery = Celery(__name__, broker='redis://localhost:6379/0', CELERY_IMPORTS=("data", ))


driver = GraphDatabase.driver(os.environ.get('NEO4J_URI', 'bolt://localhost:7687'), auth=(os.environ.get('NEO4J_USER', 'neo4j'), os.environ.get('NEO4J_PASSWORD', 'neo4j')))


def get_db():
    neo4j_db = driver.session()
    return neo4j_db


db = get_db()

query = """
        MATCH (s:Species {tax_id: $tax_id})-[]-(n:File {type: $prefix }) return n

"""
data = db.run(query, tax_id=str(tax_id), prefix="KALLISTO_INDEX").data()


class Species:

    def list_sra(self, tax_id):
        db = get_db()

        query = """
        MATCH (s:Species {tax_id: $tax_id })-[]-(f:SRA)
        RETURN f as data
        """
        data = db.run(query, tax_id=str(tax_id))
        data = [p[0] for p in data]
        # data = 'dev_stage':{p['dev_stage']} for p in data}
        # p = [i for i in data]['dev_stage'] experiment_title processed sample_accession run_accession
        db.close()
        return data


@celery.task(bind=True)
# @data_app.route('/download_sra/<string:tax_id>/<string:f>')
def task_process_sra(self, *args):
    tax_id, f = str(args[0]), args[1]
    print(tax_id)
    print('F:'+f)
    filename = f + '.sra'
    output_sra = basedir+tax_id+'/SRA/'
    #tmp_dir = 'app/static/tmp/'
    tmp_dir = '/root/ncbi/public/sra/'
    out_dir = '/root/ncbi/public/fastq/'

    if not os.path.exists(output_sra+f+"/abundance.tsv"):
        subprocess.call(["../kallisto.nf", "--transcriptome", index,
                         "--accession", f, "--output", output_sra])

        Species().processed_sra(f, tax_id, output_sra+f+".fastq.gz")

        #tax_id, user, date, prefix, path, filename
        subprocess.call(["mkdir", output_sra+f])
        print(output_sra+f)
        if os.path.exists(out_dir+f+'.fastq'):
            print("Running single", f)
            # subprocess.call(["kallisto","quant","-i",index,"-o",output_sra+f,"--single","-l","200","-s","30","-b","20",out_dir+f+".fastq"])
            subprocess.call(["fastqc", out_dir+f+'fastq', "-o", output_sra])
            subprocess.call(['rm', '', tmp_dir+f+'.fastq'])
            subprocess.call(['rm', '', tmp_dir+f+'.sra'])
            #Files().add_file(tax_id, "auto",  str(datetime.datetime.now()), 'FastQC_Html' , output_sra,  f+'.fastqc.html')
            #Files().add_file(tax_id, "auto",  str(datetime.datetime.now()), 'FastQC_Zip' , output_sra,  f+'.fastqc.zip')

        elif os.path.exists(out_dir+f+'_2.fastq'):
            print("running paired", f)
            # subprocess.call(['kallisto',"quant","-i",index,"-o",output_sra+f,"-b","20",out_dir+f+"_1.fastq",out_dir+f+"_2.fastq"])
            subprocess.call(["fastqc", out_dir+f+'_2.fastq',
                             out_dir+f+'_2.fastq', "-o", output_sra])
            subprocess.call(['rm', '', tmp_dir+f+'_1.fastq'])
            subprocess.call(['rm', '', tmp_dir+f+'_2.fastq'])
            subprocess.call(['rm', '', tmp_dir+f+'.sra'])
            #Files().add_file(tax_id, "auto",  str(datetime.datetime.now()), 'FastQC_Html' , output_sra,  f+'_1.fastqc.html')
            #Files().add_file(tax_id, "auto",  str(datetime.datetime.now()), 'FastQC_Zip' , output_sra,  f+'_1.fastqc.zip')
            #Files().add_file(tax_id, "auto",  str(datetime.datetime.now()), 'FastQC_Html' , output_sra,  f+'_2.fastqc.html')
            #Files().add_file(tax_id, "auto",  str(datetime.datetime.now()), 'FastQC_Zip' , output_sra,  f+'_2.fastqc.zip')
            print('rm'+output_sra+f+'_1.fastq.gz')
            print('rm'+output_sra+f+'_2.fastq.gz')
            return 'ok'
    else:
        print("Already processed")
        v = open('done.txt', 'a+')
        v.write(output_sra+f+'.fastq.gz\n')
        v.close()


tax_id = 1
names = []
data = Species().list_sra(3702)
for i in data:
    if i != None:
        if 'run_accession' in i:
            if i["processed"] != True:
                names.append(str(task_process_sra.apply_async(
                    [tax_id, i['run_accession']]))+i['run_accession'])


#print(f"Name of the script      : {sys.argv[0]}")

# print(f"Arguments of the script : {sys.argv[1:]=}")

# def main(argv):
#    inputfile = ''
#    outputfile = ''
#    try:
#       opts, args = getopt.getopt(argv,"hi:o:",["ifile=","ofile="])
#         names = []


#    except getopt.GetoptError:
#       print 'test.py -i <inputfile> -o <outputfile>'
#       sys.exit(2)
#    for opt, arg in opts:
#       if opt == '-h':
#          print 'test.py -i <inputfile> -o <outputfile>'
#          sys.exit()
#       elif opt in ("-i", "--ifile"):
#          inputfile = arg
#       elif opt in ("-o", "--ofile"):
#          outputfile = arg
#    print 'Input file is "', inputfile
#    print 'Output file is "', outputfile

# if __name__ == "__main__":
#    main(sys.argv[1:])
