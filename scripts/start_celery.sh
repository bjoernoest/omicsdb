celery worker -A celery_worker.celery --concurrency=4 --loglevel=info -n 'local2' --without-heartbeat

celery flower -A celery_worker.celery --broker=amqp://<user>:<password>@localhost:5672//
#celery worker -A celery_worker.celery --concurrency=3 -l info -Q fileprocess
