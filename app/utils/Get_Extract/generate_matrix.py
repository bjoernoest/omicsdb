from collections import defaultdict
import glob
import pandas as pd
all_filenames = glob.glob("/home/Bioinf/infected_Blumeria/*/abundance.tsv")
print(all_filenames)
# print(file_list)
# def generate_matrix(file_list):
#	sample_list=[]
#	sample_list.append("-")
#	tpm_dict = defaultdict(list)
#	count_dict = defaultdict(list)
#	for file in file_list:
#		file_name = file.split("/")[-2].split(".")[0]
#		print(file_name)
#		data=open(file).readlines()
#		sample_list.append(file_name)
#		for line in data[1:]:
#			line = line.strip().split("\t")
#			#print(line[0],line[4])
#			tpm_dict[line[0]].append(line[4])
#			count_dict[line[0]].append(line[3])
#
#	save = ["\t".join(sample_list)]
#	for sample in tpm_dict:
#		save.append(sample+"\t"+"\t".join(tpm_dict[sample]))
#
#	v=open("/home/Bioinf/infected_Blumeria/matrix.exp","w")
#	v.write("\n".join(save))
#	v.close()


# os.chdir("/home/oesthans/Documents/omicsdb/app/static/species/63459/SRA/")
basedir = "/home/Bioinf/infected_Blumeria/"
extension = 'tsv'


#all_filenames = [i for i in glob.glob(basedir+'*/abundance.tsv')]

# combine all files in the list
combined_csv = pd.concat([pd.read_csv(f, sep="\t", usecols=[0, 4], header=0, names=[
                         '-', f.split('/')[-2]], index_col=0) for f in all_filenames], axis=1)
# export to csv
print(combined_csv.shape)
df = combined_csv[combined_csv.var(1) > 50]
print(df.shape)
df.to_csv(basedir+"_merged.exp", sep="\t", index=True, encoding='utf-8-sig')

# generate_matrix(file_list)
