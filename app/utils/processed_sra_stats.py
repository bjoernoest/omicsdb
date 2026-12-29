import glob

species = glob.glob("/var/www/s3/species/*/")

tmp = []
for i in species:
    files = glob.glob(i+"/SRA/*/abundance.tsv")
    tmp.append(i+"\t"+str(len(files)))
v = open("/var/www/omicsdb/stats.txt", "w")
v.write("\n".join(tmp))
v.close()
