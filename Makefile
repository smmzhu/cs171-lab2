clients: client.py
	python3 client.py -p 5001 -i 1 &
	python3 client.py -p 5002 -i 2 & 
	python3 client.py -p 5003 -i 3;

master_file: master.py
	python3 master.py &

run: master_file clients
	@echo "Run completed."

run_debug: 
	python3 master.py -d & 
	python3 client.py -p 5001 -i 1 -d & 
	python3 client.py -p 5002 -i 2 -d & 
	python3 client.py -p 5003 -i 3 -d;