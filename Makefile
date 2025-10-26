clients: client.py
	python3 client.py -p 5001 & 
	python3 client.py -p 5002 & 
	python3 client.py -p 5003;

master_file: master.py
	python3 master.py &

run: master_file clients
	@echo "Run completed."
