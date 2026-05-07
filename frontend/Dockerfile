# Use a lightweight Node image
FROM node:18-alpine

# Set the working directory
WORKDIR /app

# Install dependencies first
COPY package*.json ./
RUN npm install

# Copy the React code
COPY . .

# Expose the Vite development port
EXPOSE 5173

# Run Vite and expose to all network interfaces
CMD ["npm", "run", "dev", "--", "--host", "0.0.0.0"]