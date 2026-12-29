# -*- coding: utf-8 -*-
from flask import Blueprint, request, redirect, url_for, render_template, current_app
from flask_security import Security, SQLAlchemyUserDatastore, \
    UserMixin, RoleMixin, login_required
import subprocess
import datetime
from app.admin.forms import CreateProject
from app import celery

from app.admin import admin_app

from app.models import Species, Files
from app.utils.file_processing import task_create_tabix, task_create_faidx, bgzip, task_create_kallistoindex


@admin_app.route('/sra/<int:tax_id>')
def sra(tax_id=None):
    return render_template('admin/sra.html', tax_id=tax_id)


@admin_app.route('/add/<int:tax_id>')
def add_species(tax_id):
    Species().createSpecies(tax_id)
    return redirect(url_for('data_app.species', tax_id=tax_id))


@admin_app.route('/add2/')
def clear_cache():
    return render_template('admin/sra.html')


@admin_app.route('/admin')
@login_required
def dashboard():
    form = CreateProject()
    return render_template("admin/dashboard.html", form=form)


@admin_app.route('/files/<string:tax_id>')
@login_required
def files(tax_id=None):
    files = Files.list_files(tax_id)
    return render_template("admin/file_management.html", files=files, tax_id=tax_id)


@celery.task()
def run_gffread(tax_id, gff, genome):
    s3 = '/var/www/static/species/'
    s3 = '/home/oesthans/Documents/omicsdb/app/static/species/'
    subprocess.call(['gffread', s3+tax_id+'/'+gff, '-g', s3+tax_id+'/'+genome, '-x', s3+tax_id+'/cds.fasta',
                     '-w', s3+tax_id+'/transcript.fasta', '-y', s3+tax_id+'/peptide.fasta'])  # ,'-o','filtered.gff'


@admin_app.route('/gff_read', methods=['POST', 'GET'])
def start_gffread():
    if request.method == 'GET':
        tax_id = request.args['tax_id']
        gff = request.args['gff']
        genome = request.args['genome']

        x = str(run_gffread.apply_async([tax_id, gff, genome]))
        return x


        # return "ok"
        # return redirect(url_for("admin_app.files", tax_id = tax_id))
