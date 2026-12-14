FROM php:8.3-apache

# Apache listens on 5000 (the port the Flask service used), serves ./public and
# sends every URL to index.php (/health, /predict).
RUN sed -i 's/Listen 80/Listen 5000/' /etc/apache2/ports.conf \
 && sed -i 's/<VirtualHost \*:80>/<VirtualHost *:5000>/' /etc/apache2/sites-available/000-default.conf \
 && sed -i 's#DocumentRoot /var/www/html#DocumentRoot /var/www/html/public#' /etc/apache2/sites-available/000-default.conf \
 && printf 'ServerName localhost\n<Directory /var/www/html/public>\n    Require all granted\n    FallbackResource /index.php\n</Directory>\n' > /etc/apache2/conf-available/covertype.conf \
 && a2enconf covertype

COPY public/ /var/www/html/public/
COPY src/ /var/www/html/src/
# Exported by backend/export_model_json.py (committed): meta.json + forest.json
COPY models/meta.json models/forest.json /var/www/html/models/

EXPOSE 5000
