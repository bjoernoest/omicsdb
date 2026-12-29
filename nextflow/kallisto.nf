params.transcriptome = "$baseDir/tutorial/transcriptome/transcriptome.fa"
params.name          = "RNA-Seq Abundance Analysis"
params.accession     = "PRJNA162905"
params.fragment_len  = '180'
params.fragment_sd   = '20'
params.bootstrap     = '100'
params.output        = "results/"


log.info "K A L L I S T O - N F  ~  version 0.9"
log.info "====================================="
log.info "Accession number       : ${params.project}"
log.info "transcriptome          : ${params.transcriptome}"
log.info "fragment length        : ${params.fragment_len} nt"
log.info "fragment SD            : ${params.fragment_sd} nt"
log.info "bootstraps             : ${params.bootstrap}"
log.info "output                 : ${params.output}"
log.info "\n"


/*
 * Input parameters validation
 */

transcriptome_file     = file(params.transcriptome)
accessionID            = params.accession

/*
 * validate input files
 */
if( !transcriptome_file.exists() ) exit 1, "Missing transcriptome file: ${transcriptome_file}"

int threads = Runtime.getRuntime().availableProcessors()
process fastqDump {

    publishDir params.output, mode: 'copy'

    cpus threads

    input:
    val id from accessionID

    output:
    set val(id), file('*.fastq.gz') into read_files

    script:
    """
    pretech $id
    parallel-fastq-dump --sra-id $id --threads ${task.cpus} --gzip
    """

}

    publishDir params.output, mode: 'copy'

    cpus threads

    input:
    val id from accessionID

    output:
    set val(id), file('*.fastq') into read_files

    script:
    """
    prefetch $id
    fasterq-dump --skip-technical --split-3 /root/ncbi/public/sra/$id".sra"
    rm /root/ncbi/public/sra/$id".sra"
    """
}




process mapping {
    tag "reads: $name"
    cpus threads
    input:
    file index from transcriptome_file
    set val(name), file(reads) from read_files

    output:
    file "kallisto_${name}" into kallisto_out_dirs
    //
    // Kallisto tools mapper
    //
    def single = reads instanceof Path
    if( !single ) {
        """
        mkdir kallisto_${name}
        kallisto quant -b ${params.bootstrap} -i ${index} -t ${task.cpus} -o ${params.output} ${reads}
        """
    }
    else {
        """
        mkdir kallisto_${name}
        kallisto quant --single -l ${params.fragment_len} -s ${params.fragment_sd} -b ${params.bootstrap} -i ${index} -t ${task.cpus} -o ${params.output} ${reads}
	rm ${reads}
        """
    }

}
