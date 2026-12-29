def getEntries(request, selected_page=1):
    # Get all labnotebook entries
    # return render_to_response('entries.html', { 'entries':returned_page.object_list, 'page':returned_page})


def getEntry(request, notebookSlug, entrySlug):
        # return render_to_response('entry.html', { 'entry':entry })


def getNotebooks(request):
    # return render_to_response('notebooks.html', {'notebooks':notebooks})


def getNotebook(request, notebookSlug):
    # return render_to_response('notebook.html', { 'notebook':notebookSlug, 'entries':notebook_entries })


entry
entries
notebook
notebooks


loose threads - alt der ikke er assigned.
create project
add entry - select type: text, list, file


class geneList():

    def emptyGeneList():
        query = """ MATCH (l:List {listId: {listId} })-[r]-() DELETE r """
        data = graph.run(query, listId=self.listId)

    def deleteGeneList():
        self.emptyGeneList()
        query = """MATCH (l:List {listId: {listId} }) DELETE l """
        data = graph.run(query, listId=self.listId)

    def createGeneList():

    def updateGeneList():
        self.deleteGeneList()
        query = """

        MATCH (l:List {listId: {listId} }) OPTIONAL MATCH (l)-[r]-() DELETE l,r """
