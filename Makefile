clients: client.py
	python3 client.py -p 5001 & 
	python3 client.py -p 5002 & 
	python3 client.py -p 5003;

master_file: master.py
	python3 master.py &

run: master_file clients
	@echo "Run completed."

run_debug: 
	python3 master.py -d & 
	python3 client.py -p 5001 -d & 
	python3 client.py -p 5002 -d & 
	python3 client.py -p 5003 -d;