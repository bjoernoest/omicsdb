library(DESeq2)

directory<-("D:/Owncloud/AraIso/Org")
sampleFiles <- grep(".htseq",list.files(directory),value=TRUE)
sampleFiles

sampleCondition <- sub("*.htseq","\\1",sampleFiles)
sampleTable <- data.frame(sampleName = sampleFiles,
fileName = sampleFiles,
condition = sampleCondition)
ddsHTSeq <- DESeqDataSetFromHTSeqCount(sampleTable = sampleTable,
directory = directory,
design= ~ condition)

dds <- DESeq(ddsHTSeq)

vsd <- varianceStabilizingTransformation(dds)

write.csv(as.data.frame(assay(vsd)),file="normalized.csv")