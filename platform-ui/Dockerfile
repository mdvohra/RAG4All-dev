FROM node:20-alpine AS build
WORKDIR /app
COPY platform-ui/package.json platform-ui/package-lock.json* ./
RUN npm install
COPY platform-ui/ .
COPY shared-ui/ ../shared-ui/
RUN npm run build

FROM nginx:alpine
COPY platform-ui/nginx.conf /etc/nginx/conf.d/default.conf
COPY platform-ui/docker-entrypoint.sh /docker-entrypoint.sh
RUN chmod +x /docker-entrypoint.sh && sed -i 's/\r$//' /docker-entrypoint.sh
COPY --from=build /app/dist /usr/share/nginx/html
EXPOSE 80
ENTRYPOINT ["/docker-entrypoint.sh"]
