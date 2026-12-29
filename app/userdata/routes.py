from flask import Blueprint, render_template, Response, request

from app.userdata import userdata_app

# class entry:
#    def __init__(self, id=None, title=None, creator=None, created_at=None):
#self.title = title or 'untitled'
#self.type  = type
#self.creator = creator
#        self.created_at = created_at or datetime.utcnow()
#self.type  = type

#self.phyClass = ["Plants","Fungi"]
# def create(self)
#    if type="list":

#    def getContent(self):
#        query="""
#        MATCH (e:entry) where id(entry)={entry_id}
#        """
#        if entry.type = "list":
#            return content
#
#        if entry.type = "text":
#            return content
#        return json_dumps(data)
# return '<{0} Todo: {1} by {2}>'.format(self.created, self.creator or 'None')


@userdata_app.route('/')
def main():
    entries = [{"name": "Test", "type": "File"},
               {"name": "Test", "type": "File"}]

    containers = [{"name": "Test22", "type": "Fil2e"}]
    return render_template('userdata/main.html', title="Species", entries=entries, containers=containers)


# @userdata_app.route('/entry/<entry_id:int>')
# def view_entry():
#    entry=entry(entry_id)
    # if entry.user

    #entries = [{"name":"Test", "type":"File"},{"name":"Test", "type":"File"}]

    #containers = [{"name":"Test22", "type":"Fil2e"}]
    # return render_template('userdata/main.html', title="Species", entries = entries, containers = containers)
#    return render_template("userdata/entry.html", data = entry.get_content())
