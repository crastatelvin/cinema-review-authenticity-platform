FROM node:20-alpine
WORKDIR /app
# npm ci installs exactly what package-lock.json pins (P0-03). The
# lockfile is committed; never resolve floating versions in the image.
COPY package.json package-lock.json ./
RUN npm ci
COPY . .
RUN npm run build
CMD ["npm", "run", "start"]
