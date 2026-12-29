# -*- coding: utf-8 -*-
"""
Created on Tue Feb 20 10:54:30 2018

@author: oesthansen
"""

data = open("C:/Users/oesthansen/Documents/Bioinformatics/Obo/BIOGRID-CHEMICALS-3.4.157.chemtab.txt", "r")
for line in data:
    line = line.strip().split("\t")
    print(line)
    break
