#!/bin/bash

# Offline Search Engine - Quick Setup Script

set -e

echo "=========================================="
echo "Offline Search Engine - Quick Setup"
echo "=========================================="
echo ""

# Check if Docker is installed
if ! command -v docker &> /dev/null; then
    echo "Error: Docker is not installed. Please install Docker first."
    exit 1
fi

# Check if Docker Compose is installed
if ! docker compose version &> /dev/null; then
    echo "Error: Docker Compose is not installed. Please install Docker Compose first."
    exit 1
fi

echo "✓ Docker and Docker Compose are installed"
echo ""

# Create necessary directories
echo "Creating data directories..."
mkdir -p data/zim
mkdir -p data/search_index
echo "✓ Directories created"
echo ""

# Copy .env.example to .env if it doesn't exist
if [ ! -f .env ]; then
    echo "Creating .env file..."
    cp .env.example .env
    echo "✓ .env file created"
else
    echo "✓ .env file already exists"
fi
echo ""

# Check if any .zim files exist
if [ -z "$(ls -A data/zim/*.zim 2>/dev/null)" ]; then
    echo "⚠ Warning: No .zim files found in data/zim/"
    echo "  Kiwix server will start but have no content."
    echo "  Download .zim files from: https://download.kiwix.org/zim/"
    echo ""
    read -p "Continue anyway? (y/n) " -n 1 -r
    echo ""
    if [[ ! $REPLY =~ ^[Yy]$ ]]; then
        exit 1
    fi
else
    echo "✓ Found .zim files in data/zim/"
fi
echo ""

# Build and start services
echo "Building and starting services..."
docker compose up -d --build

echo ""
echo "Waiting for services to be ready..."
sleep 10

# Check service health
echo ""
echo "Checking service health..."

# Check search engine
if curl -s http://localhost:8000/health > /dev/null; then
    echo "✓ Search Engine API is running"
else
    echo "⚠ Search Engine API may not be ready yet"
fi

# Check Kiwix
if curl -s http://localhost:8080 > /dev/null; then
    echo "✓ Kiwix Server is running"
else
    echo "⚠ Kiwix Server may not be ready yet"
fi

# Check Open WebUI
if curl -s http://localhost:3000 > /dev/null; then
    echo "✓ Open WebUI is running"
else
    echo "⚠ Open WebUI may not be ready yet"
fi

echo ""
echo "=========================================="
echo "Setup Complete!"
echo "=========================================="
echo ""
echo "Services:"
echo "  • Search Engine API:  http://localhost:8000"
echo "  • API Documentation:  http://localhost:8000/docs"
echo "  • Kiwix Server:       http://localhost:8080"
echo "  • Open WebUI:         http://localhost:3000"
echo ""
echo "Next steps:"
echo "  1. Visit http://localhost:3000 to access Open WebUI"
echo "  2. Create an account (first user is admin)"
echo "  3. Test search: curl 'http://localhost:8000/api/search?q=test'"
echo "  4. View logs: docker compose logs -f"
echo ""
echo "To stop services:"
echo "  docker compose down"
echo ""
