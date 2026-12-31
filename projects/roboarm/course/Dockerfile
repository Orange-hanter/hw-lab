FROM nginx:1.27-alpine

# Lightweight static image: only course pages and shared assets.
COPY docker/nginx.conf /etc/nginx/conf.d/default.conf
COPY docs /usr/share/nginx/html/docs
COPY assets /usr/share/nginx/html/assets

EXPOSE 80
