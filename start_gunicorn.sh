pkill gunicorn

gunicorn --bind 0.0.0.0:5001 base_wsgi:application --name flask_base --user=root --group=root  --daemon
gunicorn --bind 0.0.0.0:5002 pathogens_wsgi:application --workers=2 --name flask_pathogens --user=root --group=root  --daemon 
gunicorn --bind 0.0.0.0:5003 plants_wsgi:application --workers=3 --name flask_plants --user=root --group=root --daemon
gunicorn --bind 0.0.0.0:5004 mammals_wsgi:application --name flask_mammals --user=root --group=root --daemon
