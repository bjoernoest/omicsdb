#!/usr/bin/env python3
# -*- coding: utf-8 -*-
from app.accounts import accounts_app
from flask import render_template, current_app, request
from flask_uploads import UploadSet, configure_uploads, IMAGES, UploadNotAllowed


#from app.accounts.forms_2 import CreateProject


@accounts_app.route('/recover-password/', methods=['GET', 'POST'])
def recover_password():
    return "test"


@accounts_app.route('/upload123', methods=['GET', 'POST'])
def upload():
    if request.method == 'POST' and 'photo' in request.files:
        filename = current_app.photos.save(request.files['photo'])
        rec = Photo(filename=filename, user=g.user.id)
        rec.store()
        flash("Photo saved.")
        return redirect(url_for('show', id=rec.id))
    return render_template('accounts/upload.html')


# @accounts_app.route('/photo/<id>')
#def show(id):#
#    photo = Photo.load(id)
#    if photo is None:
#        abort(404)
#    url = photos.url(photo.filename)
#    return render_template('accounts/show.html', url=url, photo=photo)
