from flask_wtf import FlaskForm
from wtforms import TextAreaField, SelectField, StringField
from wtforms.validators import InputRequired

from app.models import Files


class BlastForm(FlaskForm):
    species = SelectField('species')
    blast_type = SelectField('blast_type')
    evalue = StringField('evalue')

    fasta = TextAreaField('fasta', [InputRequired()])

    def populate_blast_types(self):
        self.blast_type.choices = [('blastp',  'blastp'), ('blastn', 'blastn')]

    def populate_species(self):
        files = Files.get_files("blastDB")
        # ,p["species"]["taxonomy_id"]
        data = [(p["species"]["name"], p["file"]["filename"]) for p in files]

        self.species.choices = [(p["file"]["filename"], p["species"]["name"]) for p in files]
