"""Locate indexed FASTA files for a species under SPECIES_ROOT."""
import os

from flask import current_app

SEQ_TYPES = ("peptide", "cds")


class SequenceFileError(Exception):
    """A sequence file cannot be served; carries the HTTP status to return."""

    def __init__(self, message, status=404):
        super().__init__(message)
        self.message = message
        self.status = status


def fasta_path(tax_id, seq_type):
    """Absolute path of the FASTA file for (tax_id, seq_type), checked for the files pysam needs."""
    from app.models import Species

    if seq_type not in SEQ_TYPES:
        raise SequenceFileError("seq_type must be one of: %s" % ", ".join(SEQ_TYPES), 400)

    records = Species().get_faidx(tax_id, seq_type)
    if not records:
        raise SequenceFileError("No %s sequence file is registered for tax_id %s" % (seq_type, tax_id))

    stored = records[0]["p"]["path"]  # e.g. app/static/species/<tax>/<file>.fa.gz.fai
    if stored.endswith(".fai"):
        stored = stored[:-len(".fai")]
    relative = "/".join(stored.split("/")[-2:])  # <tax>/<file>.fa.gz

    root = os.path.realpath(current_app.config["SPECIES_ROOT"])
    path = os.path.realpath(os.path.join(root, relative))
    if not path.startswith(root + os.sep):
        raise SequenceFileError("Invalid sequence file path", 400)

    if not os.path.isdir(root):
        raise SequenceFileError("Sequence storage is not available on this server (SPECIES_ROOT %s is missing; "
                                "is the S3 drive mounted?)" % root, 503)
    needed = [path, path + ".fai"] + ([path + ".gzi"] if path.endswith(".gz") else [])
    missing = [os.path.basename(f) for f in needed if not os.path.isfile(f)]
    if missing:
        raise SequenceFileError("Sequence file or index not found for tax_id %s: %s" % (tax_id, ", ".join(missing)))
    return path
