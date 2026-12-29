#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Created on Sun Dec 27 13:15:48 2020

@author: oesthans
"""
filename = "/home/oesthans/Downloads/39947/39947_peptide_sativa.fa"
data = open(filename)

tmp = []

for i in data:
    if ">" in i:
        tmp.append(i.strip())
    else:
        tmp.append("".join(i.strip().split(".")))

v = open(filename, "w")
v.write("\n".join(tmp))
v.close()
