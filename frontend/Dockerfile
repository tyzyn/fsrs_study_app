FROM node:20-alpine

WORKDIR /app

# Copy package files
COPY package*.json ./

# Install dependencies
RUN npm ci

# Copy application code
COPY . .

# Expose the port React runs on
EXPOSE 3000

# Start the development server
CMD ["npm", "start"]
