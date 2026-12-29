import glob

import subprocess
import sys
import os
import random

if len(sys.argv) != 5:
    print("Error with arguments. Usage ./run_kallisto <INPUT_DIR> <OUTPUT_DIR> <KALLISTO> <INDEX>")
    quit()

input_dir = sys.argv[1]
output_dir = sys.argv[2]
kallisto = sys.argv[3]
index = sys.argv[4]

files = glob.glob(input_dir+"/*.fastq.gz")

for f in files:
    name = f.split(".")[-3].split("/")[1]
    # print(name)
    if "_1" in f or "_2" in f:
        if "_2" in f:
            name = name.split("_")[0]
            subprocess.call(["mkdir", output_dir+name])
            fi = f.split("_")[0]
            print("running paired", fi)
            subprocess.call(["bsub", "-q", "mpi", "-W", "1:00", "-R", "scratch", "-o", output_dir+"%J.kallisto_paired",
                             kallisto, "quant", "-i", index, "-o", output_dir+name, "-b", "50", fi+"_1.fastq.gz", fi+"_2.fastq.gz"])
            #print("bsub -q mpi -W 0:15 -R scratch -o to "+kallisto+"-o "+output_dir+ "--single -l 200 -s 30 -b 50"+ f)
            #print(kallisto," -o ",output_dir+name," --single -l 200 -s 30 -b 50" ,f)

    else:
        print("Running single", name)
        subprocess.call(["bsub", "-q", "mpi", "-W", "1:00", "-R", "scratch", "-o", output_dir+"%J.kallisto_single",
                         kallisto, "quant", "-i", index, "-o", output_dir+name, "--single", "-l", "200", "-s", "30", "-b", "50", f])
