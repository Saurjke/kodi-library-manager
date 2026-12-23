FROM nginx:alpine
LABEL org.opencontainers.image.version="1.19.12"
COPY nginx.conf /etc/nginx/conf.d/default.conf
# LIGHT releases already include the production build.
COPY dist/index.html /usr/share/nginx/html/index.html
COPY dist/assets/ /usr/share/nginx/html/assets/
COPY dist/badge-packs/ /usr/share/nginx/html/badge-packs/
COPY dist/klm-logo.png dist/INTER-LICENSE.txt dist/CHART-LICENSES.txt /usr/share/nginx/html/
