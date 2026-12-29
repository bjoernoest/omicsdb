#!/usr/bin/env python
import os
import ftplib
a = open("dro arrayexp.txt", "r").readlines()
for i in range(len(a)):
    a[i] = a[i].rstrip().split()[0]
# Import required python modules
print "aga"
# Define the local directory name to put data in
ddir = "D:\\"

# Change the local directory to where you want to put the data
os.chdir(ddir)

# login to FTP
f = ftplib.FTP("ftp.ebi.ac.uk")
f.login()
# loop through years
# change the remote directory


for serie in a:
    # try:
    splitta = serie.split("-")
    print splitta
    x = f.cwd("/pub/databases/microarray/data/experiment/%s/%s" % (splitta[1], serie))
    f.retrbinary("RETR %s.raw.1.zip" % serie, open("%s.zip" % serie, "wb").write)
# except:
# pass
# Close FTP connection
f.close()
