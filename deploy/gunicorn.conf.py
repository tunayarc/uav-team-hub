"""EXAMPLE. How gunicorn runs the site; uav-hub.service names this file.

There is no address here: systemd opens the socket (uav-hub.socket) and hands it over.
"""

workers = 2
worker_class = "gthread"
threads = 4
preload_app = True  # the start-up checks run once, before any worker, and say what is wrong
timeout = 60  # seconds without a sign of life before a worker is replaced
graceful_timeout = 25
accesslog = None  # the web server keeps the only one, without secret links
errorlog = "-"
control_socket_disable = True  # nobody steers it but systemd
