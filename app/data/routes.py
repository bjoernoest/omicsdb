#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Created on Sun Sep 29 08:50:02 2019

@author: oesthans
"""
from app.data import data_app
from app.models import dashboard, expressioninfo, expression, Ontology, align, bulk, Species, Domain, Gene, Ortholog, Pathway, api_query, Files, Gene_n,  data_upload, genelist
from app.utils.s3 import s3_upload
from app import cache, db,  celery
from app.utils.file_processing import *

from app.neo4j_db import driver, get_db
import boto3
from botocore.client import Config

from flask_wtf.file import FileField
from flask import Flask, Blueprint, render_template, Response, request, flash, redirect, jsonify, url_for, current_app
from flask_wtf import FlaskForm as Form
from flask_security import Security, SQLAlchemyUserDatastore, UserMixin, RoleMixin, login_required, current_user
import pysam
from .forms import bulkSubmitForm
# task_create_tabix, task_create_faidx, bgzip,task_create_kallistoindex, task_get_sra_id
import urllib
import urllib.request

#    engine = create_engine(
#        'sqlite:////home/oesthans/Documents/omicsdb/app2.db')
import re
import time
import scipy.stats
import numpy as np
import pandas as pd
import gzip
from collections import defaultdict
import json
import glob
import os
from werkzeug.utils import secure_filename
import datetime
import random
import requests
import io
import matplotlib.pyplot as plt
from subprocess import Popen, PIPE
import subprocess
from matplotlib import pyplot as plt


from scipy.cluster.hierarchy import dendrogram, linkage

import logging
log = logging.getLogger(__name__)


# Run multiQC, a quality control program for transcriptomic data files, FASTQ (SRA -> FASTQ)


def chunks(l, n):
    n = max(1, n)
    return (l[i:i+n] for i in range(0, len(l), n))


class UploadForm(Form):
    example = FileField('Example File')


@data_app.route('/s3_upload', methods=['POST', 'GET'])
def upload_page():
    form = UploadForm()
    if form.validate_on_submit():
        output = s3_upload(form.example)
        flash('{src} uploaded to S3 as {dst}'.format(
            src=form.example.data.filename, dst=output))
    return render_template('tests/upload.html', form=form)


@data_app.route('/dropzone', methods=['GET'])
def home():
    return render_template('tests/dropzone.html')


@data_app.route('/get-presigned-post', methods=['POST'])
def get_presigned_post():
    if request.method == 'POST':
        prefix = current_app.config["S3_SECRET"]
        key = current_app.config["S3_KEY"]  # str(uuid.uuid4())
        s3 = boto3.client('s3', config=Config(signature_version='s3v4'))
        post = s3.generate_presigned_post(
            Bucket=current_app.config["S3_BUCKET"],
            Key="{}/{}".format(prefix, key),
            ExpiresIn=3600,
        )
        return jsonify(post)


@celery.task(bind=True)  # ,  queue='fileprocess')
# @data_app.route('/download_sra/<string:tax_id>/<string:f>')
def task_process_sra(self, *args):
    tax_id, f = str(args[0]), args[1]
    filename = f + '.sra'
    output_sra = "/var/www/s3/species/"+tax_id+'/SRA/'
    sra_dir = '/root/ncbi/public/sra/'
    fastq_dir = '/root/ncbi/public/fastq/'
    x = glob.glob("/var/www/s3/species/"+tax_id+"/SRA/"+f+"*.zip")
    p = [p for p in x if "_2" in p]
    if p == 2:
        qc = True
    elif p == 0:
        if len(x) == 1:
            qc = True
        else:
            qc = False
    else:
        qc = False

    if not os.path.exists(output_sra+f+"/abundance.tsv"):
        index = "/var/www/s3/species/"+tax_id+"/" + \
            Files().get_file(tax_id, 'KALLISTO_INDEX')[0]["n"]['filename']
        if not os.path.exists(sra_dir+filename):
            subprocess.call(
                ["/home/sratoolkit/bin/prefetch", f, "-O", sra_dir])
            subprocess.call(["/home/sratoolkit/bin/fasterq-dump", "--skip-technical",
                             "--split-3", sra_dir+f+"/"+filename, "-o", f+".fastq", "-O", fastq_dir])

        if os.path.exists(fastq_dir+f+'.fastq'):
            subprocess.call(["kallisto", "quant", "-i", index, "-o", output_sra+f,
                             "--single", "-l", "200", "-s", "30", "-b", "20", fastq_dir+f+".fastq"])
            log.debug("fastqc")
            subprocess.call(["fastqc", fastq_dir+f+'.fastq', "-o", output_sra])
            subprocess.call(['rm', fastq_dir+f+'.fastq'])
            subprocess.call(['rm', sra_dir+f+"/"+filename])
            Species().processed_sra(f, tax_id, output_sra+f)
            Files().add_file(tax_id, "auto",  str(datetime.datetime.now()),
                             'FastQC_Html', output_sra,  f+'.fastqc.html')
            Files().add_file(tax_id, "auto",  str(datetime.datetime.now()),
                             'FastQC_Zip', output_sra,  f+'.fastqc.zip')

        elif os.path.exists(fastq_dir+f+'_2.fastq'):
            log.debug("%s %s", "running paired", f)
            subprocess.call(['kallisto', "quant", "-i", index, "-o", output_sra+f,
                             "-b", "20", fastq_dir+f+"_1.fastq", fastq_dir+f+"_2.fastq"])
            subprocess.call(["fastqc", fastq_dir+f+'_1.fastq',
                             fastq_dir+f+'_2.fastq', "-o", output_sra])
            log.debug("fastqc")
            subprocess.call(['rm', fastq_dir+f+'_1.fastq'])
            subprocess.call(['rm', fastq_dir+f+'_2.fastq'])
            subprocess.call(['rm', sra_dir+f+"/"+filename])
            Species().processed_sra(f, tax_id, output_sra+f)
            Files().add_file(tax_id, "auto",  str(datetime.datetime.now()),
                             'FastQC_Html', output_sra,  f+'_1.fastqc.html')
            Files().add_file(tax_id, "auto",  str(datetime.datetime.now()),
                             'FastQC_Zip', output_sra,  f+'_1.fastqc.zip')
            Files().add_file(tax_id, "auto",  str(datetime.datetime.now()),
                             'FastQC_Html', output_sra,  f+'_2.fastqc.html')
            Files().add_file(tax_id, "auto",  str(datetime.datetime.now()),
                             'FastQC_Zip', output_sra,  f+'_2.fastqc.zip')
            return 'ok'
    else:
        log.debug("Already processed")
        v = open('done.txt', 'a+')
        v.write(output_sra+f+'.fastq.gz\n')
        v.close()


#
# Process SRA files, they are files containing transcriptomic data
@celery.task(bind=True)
# @data_app.route('/download_sra/<string:tax_id>/<string:f>')
def task_process_sra3(self, *args):
    tax_id, f = str(args[0]), args[1]
    log.debug("%s", tax_id)
    log.debug("%s", 'F:'+f)
    url = "ftp://ftp-trace.ncbi.nih.gov/sra/sra-instant/reads/ByRun/sra/%s/%s/%s/%s.sra" % (
        f[:3], f[:6], f, f)
    filename = f + '.sra'
    output_sra = basedir+tax_id+'/SRA/'
    tmp_dir = '/root/ncbi/public/sra/'
    out_dir = '/root/ncbi/public/fastq/'
    if not os.path.exists(output_sra+f+"/abundance.tsv"):
        # if not os.path.exists(os.path.join(output_sra,filename)):
        index = Files().get_file(tax_id, 'KALLISTO_INDEX')[0]["n"]['path']

        log.debug("%s", output_sra+filename)
        subprocess.call(["/home/sratoolkit/bin/prefetch", f])
        log.debug("download succcessfull")
        # if not os.path.exists(os.path.join(output_sra,f+".fastq.gz")):
        subprocess.call(["fasterq-dump", "--skip-technical",
                         "--split-3", tmp_dir+filename, "-o", f, "-O", out_dir])
        Species().processed_sra(f, tax_id, output_sra+f+".fastq.gz")

        #tax_id, user, date, prefix, path, filename

        subprocess.call(["mkdir", output_sra+f])
        log.debug("%s", output_sra+f)
        if os.path.exists(fastq_dir+f+'.fastq'):
            log.debug("%s %s", "Running single", f)
            subprocess.call(["kallisto", "quant", "-i", index, "-o", output_sra+f,
                             "--single", "-l", "200", "-s", "30", "-b", "20", fastq_dir+f+".fastq"])
            subprocess.call(["fastqc", fastq_dir+f+'fastq', "-o", output_sra])
            subprocess.call(['rm', '', sra_dir+f+'.fastq'])
            subprocess.call(['rm', '', sra_dir+f+'.sra'])
            Files().add_file(tax_id, "auto",  str(datetime.datetime.now()),
                             'FastQC_Html', output_sra,  f+'.fastqc.html')
            Files().add_file(tax_id, "auto",  str(datetime.datetime.now()),
                             'FastQC_Zip', output_sra,  f+'.fastqc.zip')

        elif os.path.exists(fastq_dir+f+'_2.fastq'):
            log.debug("%s %s", "running paired", f)
            subprocess.call(['kallisto', "quant", "-i", index, "-o", output_sra+f,
                             "-b", "20", fastq_dir+f+"_1.fastq", fastq_dir+f+"_2.fastq"])
            subprocess.call(["fastqc", fastq_dir+f+'_2.fastq.gz',
                             fastq_dir+f+'_2.fastq.gz', "-o", output_sra])
            subprocess.call(['rm', '', sra_dir+f+'_1.fastq.gz'])
            subprocess.call(['rm', '', sra_dir+f+'_2.fastq.gz'])
            subprocess.call(['rm', '', sra_dir+f+'.sra'])
            Files().add_file(tax_id, "auto",  str(datetime.datetime.now()),
                             'FastQC_Html', output_sra,  f+'_1.fastqc.html')
            Files().add_file(tax_id, "auto",  str(datetime.datetime.now()),
                             'FastQC_Zip', output_sra,  f+'_1.fastqc.zip')
            Files().add_file(tax_id, "auto",  str(datetime.datetime.now()),
                             'FastQC_Html', output_sra,  f+'_2.fastqc.html')
            Files().add_file(tax_id, "auto",  str(datetime.datetime.now()),
                             'FastQC_Zip', output_sra,  f+'_2.fastqc.zip')

            log.debug("%s", 'rm'+output_sra+f+'_2.fastq.gz')
        return 'ok'
    else:
        log.debug("Already processed")
        v = open('done.txt', 'a+')
        v.write(output_sra+f+'.fastq.gz\n')
        v.close()


@data_app.route('/files')
@data_app.route('/files/<folder>')
def species_folders(folder=None):
    if folder == None:
        species_dic = defaultdict(list)

        globber = glob.glob("FlaskApp/static/RawData/Phytozome/*/")
        for i in globber:
            species_dic[i.split("Phytozome")[-1].strip("\\")] = i
        return Response(json.dumps(species_dic), mimetype='application/json')
    else:
        globber = glob.glob(
            "FlaskApp/static/RawData/Phytozome/"+folder+"/*/*", recursive=True)
        species_dic = defaultdict(dict)
        for i in globber:
            x = i.split("\\")[-1]
            if ".fa" in i:

                species_dic["Seq"][x] = i
            if ".gff" in i:
                species_dic["GFF"][x] = i

        return Response(json.dumps(species_dic), mimetype='application/json')


@data_app.route('/show_file/<file>')
def show_file(file=None):
    if file != None:
        show_lines = []
        with open(file) as fileobject:
            for line in fileobject:
                show_lines.append(line)
        return Response(json.dumps(show_lines), mimetype='application/json')
    else:
        return "error"

#
# The web route that calls the process SRA function
@data_app.route('/process_sra/<int:tax_id>')
def process_sra(tax_id=None):
    names = []
    data = Species().list_sra(tax_id, processed=False)
    log.debug("%s", data)
    for i in data:
        if i != None:
            if 'run_accession' in i:
                if i["processed"] != True:
                    names.append(str(task_process_sra.apply_async(
                        [tax_id, i['run_accession']]))+i['run_accession'])

        # except:
    return jsonify(names)


# Run multiQC, a quality control program for transcriptomic data files, FASTQ (SRA -> FASTQ)
@celery.task(bind=True)
def task_run_multiqc(self, tax_id=None):
    try:
        subprocess.call(['multiqc', '-f', '-o', basedir +
                         str(tax_id), basedir+str(tax_id)])
        Files().add_file(tax_id, 'auto',  str(datetime.datetime.now()), 'MultiQC',
                         basedir+'/'+str(tax_id)+'multiqc_report.html', 'multiqc_report.html')
        flash('Started multiqc', 'success')
    except:
        flash('Failed multiqc', 'success')

# the route calling the run multiqc tasks


@data_app.route('/run/multiqc/<string:tax_id>')
def run_multiqc(tax_id):
    task_id = str(task_run_multiqc.apply_async([tax_id]))
    return task_id
    # return jsonify({}), 202, {'Location': url_for('taskstatus',
    #                                              task_id=task.id)})


@celery.task(bind=True,  queue='fileprocess')
def task_run_interpro(self, *arg):
    tax_id = arg[0]
    file = Species().get_file(tax_id, 'peptide')
    # Get peptide file
    output_dir = basedir+tax_id+'/'
    subprocess.call(['/home/interproscan-5.39-77.0/interproscan.sh', '-i', file["path"],
                     '-dp', '-iprlookup', '--goterms', '--pathways', '--cpu 1', '-d', output-dir])


@data_app.route('/run_interproscan/<string:tax_id>')
def run_interproscan(tax_id):
    task_id = str(task_run_interpro.apply_async([tax_id]))
    return task_id
    # return jsonify({}), 202, {'Location': url_for('taskstatus',
    #                                              task_id=task.id)})


@data_app.route("/run_e2p2/<string:tax_id>")
def run_e2p2():

    return ""


@data_app.route('/fulltext')
def fulltext():
    return render_template("data/fulltext.html")


@celery.task(bind=True)
def task_generate_network(self, tax_id):

    exp_mat = Files().get_file(tax_id, 'MERGED_EXP')
    x = correlation(exp_mat, 0.6)
    upload_network(edgelist, tax_id, "coexpression", "coexpression")


@data_app.route('/run/generate_network/<string:tax_id>')
def run_generate_network(tax_id):
    task_id = str(task_generate_network.apply_async([tax_id]))
    return task_id


@data_app.route('/run/merge_files/<string:tax_id>')
def run_merge_files(tax_id):
    task_id = str(task_merge_files.apply_async([tax_id]))
    return task_id


@data_app.route('/get_sra_id/<string:tax_id>/<name>')
def get_sra_id(tax_id=None, name=None):
    input = (str(tax_id), name)
    task = task_get_sra_id.apply_async(input)
    return task.id


@data_app.route('/get_metadata/<string:tax_id>')
def get_metadata(tax_id=None, name=None):
    input = [str(tax_id)]

    task = task_get_metadata.apply_async(input)
    return task.id


@celery.task(bind=True)
def long_task(self):
    """Background task that runs a long function with progress reports."""
    verb = ['Starting up', 'Booting', 'Repairing', 'Loading', 'Checking']
    adjective = ['master', 'radiant', 'silent', 'harmonic', 'fast']
    noun = ['solar array', 'particle reshaper', 'cosmic ray', 'orbiter', 'bit']
    message = ''
    total = random.randint(10, 50)
    for i in range(total):
        if not message or random.random() < 0.25:
            message = '{0} {1} {2}...'.format(random.choice(verb),
                                              random.choice(adjective),
                                              random.choice(noun))
        self.update_state(state='PROGRESS',
                          meta={'current': i, 'total': total,
                                'status': message})
        time.sleep(1)
    return {'current': 100, 'total': 100, 'status': 'Task completed!',
            'result': 42}


@data_app.route('/longtask')
def longtask():
    task = long_task.apply_async()
    return jsonify({}, 202, {'Location': url_for('data_app.taskstatus', task_id=task.id)})


@data_app.route('/status/<task_id>')
def taskstatus(task_id):
    task = long_task.AsyncResult(task_id)
    if task.state == 'PENDING':
        # job did not start yet
        response = {
            'state': task.state,
            'current': 0,
            'total': 1,
            'status': 'Pending...'
        }
    elif task.state != 'FAILURE':
        response = {
            'state': task.state,
            'current': task.info.get('current', 0),
            'total': task.info.get('total', 1),
            'status': task.info.get('status', '')
        }
        if 'result' in task.info:
            response['result'] = task.info['result']
    else:
        # something went wrong in the background job
        response = {
            'state': task.state,
            'current': 1,
            'total': 1,
            'status': str(task.info),  # this is the exception raised
        }
    return jsonify(response)


@celery.task
def download(url, filename):
    """
    Download a page and save it to the BASEDIR directory
      url: the url to download
      filename: the filename used to save the url in BASEDIR
    """
    response = urllib.request.urlopen(url)
    data = response.read()
    with open(basedir+"/"+filename, 'wb') as file:
        file.write(data)
    file.close()


@celery.task
def list_files():
    """ Return an array of all downloaded files """
    return os.listdir(basedir)


def getExp(accession_list=None):
    try:
        accession = accession_list
        exp = expression.query.filter(
            func.upper(expression.accession).in_(accession_list)).all()
        sampleNames = []
        sampleValues = defaultdict(list)
        eDic = defaultdict(dict)
        expressionDic = defaultdict(dict)

        for i in exp:
            sampleValues[i.sample].append(i.exp)
            s = i.species
            eDic[i.sample][i.accession] = i.exp

        expInfo = expressioninfo.query.filter_by(species=s)  # return(t)
        for i in expInfo:
            for j in eDic[i.sample]:
                if j in expressionDic[i.sampleDescription]:
                    expressionDic[i.sampleDescription][j].append(
                        eDic[i.sample][j])
                else:
                    expressionDic[i.sampleDescription][j] = [eDic[i.sample][j]]
        np_array = []
        keyList = expressionDic.keys()
        keyList = sorted(keyList)
        temp_expressionValues = defaultdict(list)
        for sample in keyList:
            temp_sampleNames, temp_error = [], []
            for accession in expressionDic[sample]:
                x = [i for i in expressionDic[sample][accession] if i != None]
                avg = np.mean(x)
                std = np.std(x)
                temp_expressionValues[accession].append(avg)
                temp_error.append(std)
                temp_sampleNames.append(sample)
                sampleNames += temp_sampleNames
        accession2, expression2, sampleNames2 = [], [], []
        for i in temp_expressionValues:
            accession2.append(i)
            expression2.append(temp_expressionValues[i])
            sampleNames2.append(list(set(sampleNames)))

        return accession2, expression2, sampleNames2
    except:
        return [], [], []


@data_app.route("/tests/network/<int:tax_id>/<string:accession>")
def create_network(tax_id, accession):
    network = Gene(accession).findManyNeighbors(tax_id)
    return network
# Create blastdb
@data_app.route('/create_blastdb/<tax_id>/<file_type>')
def create_blastdb(tax_id, file_type):
    fasta = Species().get_file(tax_id, file_type)
    fasta = fasta["path"]
    if file_type == "peptide":
        dbtype = "prot"
    else:
        dbtype = "nucl"
        subprocess.call(['makeblastdb', '-in', fasta, '-dbtype',
                         dbtype, '-out', ".".join(fasta.split(".")[:-1])])
    Files().add_file(tax_id, "user", "date", "blastDB",
                     fasta, ".".join(fasta.split(".")[:-1]))
    return "ok"


@data_app.route('/sra/<string:tax_id>')
@data_app.route('/sra/<string:tax_id>', methods=['POST'])
def sra(tax_id=None):
    db = get_db()
    query = """MATCH (s:Species {tax_id: toString($id)})-[:HAS_DATA]-(f)
    RETURN f as sra_list"""
    data = db.run(query, id=tax_id)
    data = [p for p in data]
    if request.method == 'POST':
        sra_input = request.form.get('SRA')
        sra_list = [sra for sra in sra_input.split()]
        query = """MATCH (s:Species {tax_id: toString( $id })
        UNWIND $sra_list as sra_elements
        MERGE (f:SRA {id:sra_elements})
        MERGE (s)-[:HAS_DATA]-(f)
        ON CREATE SET f.processed = False;
        """
        try:
            db.run(query, id=tax_id, sra_list=sra_list)
            # UNWIND MERGE
            for i in sra_list:
                flash('Successfully added SRA file: '+str(i), 'success')
        except:
            flash('Something went wrong, please try again', 'error')
    db.close()

    return render_template("data/species_data.html", tax_id=tax_id, sra_list=data)


@data_app.route('/species/<string:tax_id>/<string:kingdom>/create')
def create_species(tax_id=None, kingdom=None):
    # try:

    try:
        # return x
        info = Species().speciesProfile(tax_id)
        examples = Species().examples(tax_id)
        flash('Successfully create species', 'success')
        return render_template('data/species_info.html', title="Species", species=info, examples=examples)
    except OSError as e:
        return str('e')


@data_app.route('/species/<string:tax_id>/<string:accession>')
def gene(tax_id=None, accession=None):
    return "test"
    #if current_user.is_authenticated:
    #else:
    gene_info = Gene(accession).getOneGene()

    if gene_info == None:
        resolved = Gene(accession).resolve_accession(tax_id)
        if resolved and resolved != accession:
            return redirect(url_for('data_app.gene', tax_id=tax_id, accession=resolved))
        result = Gene(accession).findAlternative(tax_id)
        return render_template("data/not_found.html", result=result, tax_id=tax_id), 404
    favorite = gene_info.get("favorite") is not None
    return render_template("data/gene_info.html", accession=accession, species=tax_id, gene_info=gene_info["gene"], favorite=favorite)


UPLOAD_FOLDER = 'app/static/'
ALLOWED_EXTENSIONS = set(
    ['fna', 'txt', 'pdf', 'png', 'jpg', 'jpeg', 'gif', 'fa', 'fasta', 'gff', 'gff3', 'gz', 'faa'])


def allowed_file(filename):
    return '.' in filename and \
           filename.rsplit('.', 1)[1].lower() in ALLOWED_EXTENSIONS


def uploader(file, prefix, tax_id, user):
    if file.filename == '':
        flash('No selected file', 'error')
        return redirect(request.url)

    if file and allowed_file(file.filename):
        if file.filename.endswith(".gz"):
            filename = tax_id+"_"+prefix+"_" + \
                secure_filename(file.filename).strip('.gz')
            path = os.path.join(UPLOAD_FOLDER, 'species', tax_id, filename)

            f = open(path, "w")
            f.write(gzip.open(file, 'rb').read())
            f.close()
            Files().add_file(int(tax_id), 'user',  str(datetime.datetime.now().date()),
                             prefix, path,  secure_filename(file.filename))
        else:
            filename = tax_id+"_"+prefix+"_"+secure_filename(file.filename)
            path = os.path.join(UPLOAD_FOLDER, 'species', tax_id, filename)

            Files().add_file(int(tax_id), 'user',  str(datetime.datetime.now().date()),
                             prefix, path,  secure_filename(file.filename))

            file.save(path)
    else:
        flash("Filetype not allowed")


@data_app.route('/uploaded/<string:tax_id>/<string:filename>/prefix')
def finished_upload(tax_id=None, filename=None):
    path = os.path.join(UPLOAD_FOLDER, 'species', tax_id, filename)
    tax_id, path
    bgzip(path)

    if prefix == "peptide" or prefix == 'cdna' or prefix == "cds":
        task_create_faidx(path, 'faidx', tax_id)
        if prefix == 'transcript' or prefix == 'cdna':
            task_create_kallistoindex(path, tax_id, user)
    if prefix == "gff":
        task_create_tabix(path)
        flash('GFF', "success")
        if prefix == "annotation":
            try:
                task_upload_annotation(tax_id, path)
                flash("Annotation", "success")
            except:
                flash("Annotation didnt work", "success")
    flash(secure_filename(filename), "success")


@data_app.route('/upload', methods=['POST'])
def upload():
    tax_id = str(request.form.get('tax_id'))
    info = Species().speciesProfile(str(tax_id))
    examples = Species().examples(str(tax_id))
    for file in request.files:
        if "pep" in file.lower():
            prefix = "peptide"
        elif "cdna" in file.lower():
            prefix = "cdna"
        elif "genom" in file.lower():
            prefix = "genome"
        elif "gff" in file.lower():
            prefix = "gff"

        uploader(request.files[file], file, tax_id, "current_user")

    return render_template('data/species_info.html', title="Species", species=info, examples=examples)


@data_app.route('/2/<string:tax_id>/<string:accession>/gff')
def geneGetGFF(tax_id, accession):
    url = Species().get_file(tax_id, 'gff')
    gene = Gene(accession).getOneGene()

    tbx = pysam.TabixFile(url['path']+'.sorted.gz')

    # for row in tbx.fetch(gene["chr"], int(gene["start"]), int(gene["stop"])):
    gff_out = []
    export = []
    for i in gff_out:
        export.append({"start": i.start, "stop": i.end, "transcript": i.attributes, "locus": i.sequence,
                       "feature": i.feature, "strand": i.strand, "score": i.score, "frame": i.frame})
    export = {"data": export}
    return export


@data_app.route('/api/species/<tax_id>/files')
def species_files(tax_id):
    data = Files.list_files(tax_id)
    tmp = []
    for i in data:
        dicto = {}
        for j in i["file"]:
            dicto[j] = i["file"][j]
        tmp.append(dicto)
    data = {"data": tmp}

    return jsonify(data)


@data_app.route('/species')
@data_app.route('/species/')
@data_app.route('/species/<string:tax_id>', methods=['GET', 'POST'])
@cache.cached(query_string=True)
def species(tax_id=None):
    if tax_id == None:
        return render_template('data/species_list.html', title="Species")
    else:
        info = Species().speciesProfile(tax_id)
        examples = Species().examples(tax_id)
        # go

        return render_template('data/species_info.html', title="Species", species=info, examples=examples)


@data_app.route('/search', methods=["GET"])
@cache.cached(query_string=True)
def query(tax_id=None):
    query = request.args.get('search')
    tax_id = request.args.get('species')
    if query != None and len(query) > 2:
        return render_template("data/query_result.html", query=query, tax_id=tax_id)
    elif not tax_id:
        flash('Pick a species to search in', 'error')
        return redirect(url_for('data_app.species'))
    else:
        info = Species().speciesProfile(tax_id)
        examples = Species().examples(tax_id)

        flash('You have to enter more than 3 characters', 'error')
        return render_template('data/species_info.html', title="Species", species=info, examples=examples)

        # return redirect(species(tax_id))


@data_app.route('/pathway/<pw_id>')
def pathway(pw_id=None):
    pathway_info = Pathway(pw_id).get_pw()
    pathway_members = Pathway(pw_id).get_members()
    return render_template("data/pathway_info.html", pathway_info=pathway_info, pathway_members=pathway_members)


@data_app.route('/genelist')
def manage_genelist():
    return render_template("data/genelist.html")


@data_app.route('/api/display/<tax_id>/<file>/<type>', methods=['GET', 'POST'])
def api_display(tax_id=None, file=None, type=None):
    if type == "FastQC_Html":

        url = "http://127.0.0.1:5000/static/species/69332/SRA/SRR7894380_2_fastqc.html"

        page = urllib.request.urlopen(url).read()
        return page

    df = pd.read_csv('app/static/species/'+tax_id+"/SRA/" +
                     file+"/abundance.tsv", sep="\t")
    return df.head().to_html()


@data_app.route('/api/genelist', methods=['GET', 'POST'])
def api_genelist():
    """Rows (name, function, species, orthologs) for a comma separated list of gene names."""
    names = [t.strip() for t in request.values.get('data', '').split(',') if t.strip()][:500]
    return jsonify({"data": Species().genes_by_name(names, request.values.get('tax_id'))})


@data_app.route('/ontology/<term>')
def ontology(term=None):
    term_info = Ontology(term).getOntoTerm()[0]["ontology"]
    return render_template("data/ontology_info.html", term_info=term_info, term=term)


@data_app.route('/<string:accession>/geneGetOntology/')
def getOnto(accession):
    data = Gene(accession).getGO()
    export = {"data": [dict(i["ontology"], evidence=i["evidence"]) for i in data]}
    return json.dumps(export)


@data_app.route('/run/dendrogram/<string:tax_id>')
def run_dendrogram(tax_id):
    task_id = str(task_run_multiqc.apply_async([tax_id]))
    return task_id
    # return jsonify({}), 202, {'Location': url_for('taskstatus',


@data_app.route('/test2')
def test():

    return render_template("data/test.html", species=3702, name='AT4G29180.1')


@data_app.route('/ortholog/<ortholog>')
def ortholog(ortholog=None):
    # The gene list and co-occurring orthologs are loaded by the page in pages of
    # 500 (see /api/ortholog/<id>/members and /neighbors).
    cited_by = Ortholog(ortholog).cited_by()
    return render_template("data/ortholog_info.html", ortholog=ortholog, cited_by=cited_by)


@data_app.route('/domain/<id>')
def domain(id=None):
    neighbors = Domain(id).findDomainNeighbors()
    cited_by = Domain(id).cited_by()

    return render_template("data/domain_info.html", domain=id,  cited_by=cited_by, neighbors=neighbors)


@data_app.route('/export', methods=["GET", "POST"])
@data_app.route('/export/<tax_id>', methods=["GET", "POST"])
def bulk_export(tax_id=None):
    return render_template('tools/bulk_export.html', species=tax_id)


@data_app.route('/api/similar/<query>')
def api_similar(query=None):
    if query == None:
        return "Lacking a query"
    else:
        q = Gene(query).findSimilar()
        data = {'data': [{'accession': p["gene"]['name'], 'function':p["gene"]['function'],'tax_id':p["gene"]['species'], 'species':p["species"], 'total':p["ortho"], 'shared':p["shared"]} for p in q]}
        return jsonify(data)


@data_app.route('/similar')
@data_app.route('/similar/<string:tax_id>/<query>')
def similar(query=None, tax_id=None):
    if query == None:
        return "Lacking a query"
    else:
        query = query
        return render_template("data/similar_networks.html", query=query, tax_id=tax_id, title="Genes with similar pattern to: "+query)


@data_app.route('/api/align/<query>')
def api_align(query=None):
    q = query.split(",")
    # return q
    data = align(q).alignGenes()
    return jsonify(data)


@data_app.route('/align', methods=["GET"])
def alignO():
    q = request.args.getlist('gene')
    q = ",".join(q)
    return render_template("data/align_networks.html", result=q)


@data_app.route('/GO/<id>')
def go(id=None):
    data = Gene(id).getGO()
    result = []
    for i in data:
        result.append({"namespace": i[0]["namespace"], "name": i[0]
                       ["name"], "function": i[0]["function"], "evidence": i[1]})
    return Response(json.dumps(result), mimetype='application/json')


# - to api

# beta, process new species and files
@data_app.route('/api_dashboard/<species>/<genelist>')
def api_dashboard(species=None, genelist=None):
    genelist = genelist.split(",")
    result = api_query(genelist).query_genelist(genelist)

    return Response(json.dumps(result), mimetype='application/json')
    # return json.dumps(result)


@login_required
@data_app.route("/favorites")
def favorites():
    if current_user.is_authenticated:
        favorites = genelist(current_user.email).view("Favorites")
        return render_template("userdata/favorites.html", title="Favorites")
    return "Something happened"


@data_app.route('/analyze')
@data_app.route('/analyze/<species>/<genelist>')
def bulk_analyze(species=None, genelist=None):
    if genelist == None or species == None:
        form = bulkSubmitForm()
        species = Species().getSpecies()
        return render_template('tools/bulk_search.html', form=form, type="data_app.bulk_analyze", species=species)
    else:
        return render_template("tools/bulk_analyze.html", genelist=genelist, species=species)


@data_app.route('/dashboard/<tax_id>/<genelist>')
def gene_dashboard(tax_id=None, genelist=None):
    return render_template("data/gene_dashboard.html", species=tax_id, genelist=genelist)


@data_app.route('/api/gene/<string:tax_id>/<string:accession>/info')
def gene2(id=None, accession=None):
    gene_info = Gene(accession).getOneGene()
    orthologs = Gene(accession).getOrthologs()

    data = Gene(accession).getOneGene()
    export = {i: data[i] for i in data}
    return jsonify(export)


@data_app.route('/upload_expression/<tax_id>/<sample>')
def upload_expression(sample=None, tax_id=None):
    file = "/home/oesthans/Documents/omicsdb/app/static/species/" + \
        tax_id+"/SRA/"+sample+"/abundance.tsv"
    conn = engine.connect().connection
    cursor = conn.cursor()
    conn = engine.connect()
    conn.execute(
        "SELECT * FROM expressioninfo WHERE expressioninfo.sample = 'SRR771926'")


    exists = expressioninfo.query.filter_by(sample="sample").scalar()  # all
    if cursor.session.query(expressioninfo.id).filter_by(sample='SRR771926').scalar() is not None:
        return exists
    else:
        return sample
        # exists =
        data = Species().get_sra(run)
        # GET SRA INFO
        # run_accession
        u = expressioninfo(species=tax_id, array="", experiment=i["study"], sample=i["accession"],
                           sampleName=i["alias"], sampleDescription=i["sample_description"], log2="", tissue=i["tissue"])
        cursor.session.add(u)

        df.to_sql('expressioninfo', engine, if_exists='append', index=False)

        #species, arrray, experiment, sample, sampleName, sampleDescription, log2, tissue
        #species, accession, exp, sample
        chunksize = 10000
        j, i = 0, 0
        # https://www.youtube.com/watch?v=xKMyk4wDHnQ
        tax_id = "69332"
        sample = "DRR100293"
        for df in pd.read_csv(file, chunksize=chunksize, iterator=True, sep="\t"):
            df = df.drop(["length", "eff_length", "est_counts"], axis=1)
            df.columns = ["accession", "exp"]
            df["sample"] = sample
            df["species"] = tax_id
            # df = df.rename(columns = )
            df.index += j
            df.to_sql('expression', engine, if_exists='append', index=False)
            j = df.index[-1]+1

        return "success"

        #create in expressioninfo

        #    upload
