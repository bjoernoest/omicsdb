# -*- coding: utf-8 -*-
from flask import Blueprint, render_template, current_app

from app.main import main_app
from app.models import Species

from app.models import publications


@main_app.route('/')
def index():

    if "base" in current_app.config["subdomain"]:
        return render_template('main/index.html')
    else:
        species = Species().getSpecies()
        return render_template('main/section_frontpage.html', species=species)


@main_app.route('/publications/<doi>')
def publication(doi=None):
    data = publications(doi).getPublication()
    genes = publications(doi).getGenes()
    return render_template("data/publication_info.html", data=data[0][0], genes=genes)


@main_app.route('/section_frontpage')
def section_frontpage():
    return render_template('main/section_frontpage.html')


@main_app.route('/frontpage')
def frontpage():
    return render_template('main/index.html')

@main_app.route('/resources')
@main_app.route('/resources/')
def resources():
    return render_template('main/resources.html')


@main_app.route('/about')
@main_app.route('/about/')
def about():
    return render_template('main/about.html')


@main_app.route('/help')
@main_app.route('/help/')
def help():
    return render_template('main/help.html')


@main_app.route('/contact')
@main_app.route('/contact/')
def contact():
    return render_template('main/contact.html')


@main_app.route('/prices')
@main_app.route('/prices/')
def prices():
    return render_template('main/contact.html')


@main_app.route('/terms')
def terms():
    return render_template('main/termsconditions.html')


@main_app.route('/impressum')
@main_app.route('/impressum/')
def impressum():
    return render_template('main/impressum.html')

@main_app.route('/robots.txt')
def robots():
    text = ['User-agent: googlebotDisallow: /api/']
    return text[0]
