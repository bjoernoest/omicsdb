#!/usr/bin/env python3
import subprocess
import sys
import os
import re
import random

if len(sys.argv) != 4:
    print("Error with arguments. Usage ./sra_to_fastq.py <INPUT_DIR> <OUTPUT_DIR> <FASTQ DIR>")
    quit()

input_dir = sys.argv[1]
output_dir = sys.argv[2]
fastqc_dir = sys.argv[3]

# Convert .sra file to fastq
sra_files = [f for f in os.listdir(input_dir)]
random.shuffle(sra_files)
for sra_file in sra_files:
    print(sra_file)
    if sra_file.endswith('.fastq.gz'):
        path = os.path.join(input_dir, sra_file)

        #output_a = os.path.join(output_dir, sra_file.replace('.sra', '.fastq.gz'))
        #output_b = os.path.join(output_dir, sra_file.replace('.sra', '_1.fastq.gz'))

        # if not (os.path.exists(output_a) or os.path.exists(output_b)):
        #   print("Converting", path)
        #   subprocess.call(["bsub","-q","mpi","-W","0:30", "-R", "scratch", "-o", output_dir+"/%J.fastq_dump", fastq_dir+"fastq-dump", "--gzip", "--skip-technical", "--readids", "--dumpbase", "--split-3", path, "-O", output_dir])
        ##subprocess.call([fastq_dir+"fastq-dump", "--gzip", "--skip-technical", "--readids", "--dumpbase", "--split-3", path, "-O", output_dir])
        subprocess.call(["bsub", "-q", "mpi", "-W", "0:30", "-R", "scratch", "-o", output_dir +
                         "%J.fastqc", "/usr/users/bhansen3/software/FastQC/fastqc", path, "-o", output_dir])
        # else:
        #    print("File exists, skipping", path)
