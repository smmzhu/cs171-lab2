PORT1 ?= 5001
PORT2 ?= 5002
PORT3 ?= 5003
PORT ?= 5004

clients: client.py
	python3 client.py -p $(PORT1) -i 1 &
	python3 client.py -p $(PORT2) -i 2 & 
	python3 client.py -p $(PORT3) -i 3;

master_file: master.py
	python3 master.py &

# these jits are stupid and this is their entry point
# this is identical to run
run_clients: master_file clients
	@echo "Run completed."

run: master_file clients
	@echo "Run completed."

run_debug: 
	python3 master.py -d & 
	python3 client.py -p $(PORT1) -i 1 -d & 
	python3 client.py -p $(PORT2) -i 2 -d & 
	python3 client.py -p $(PORT3) -i 3 -d;

die:
	# Kill any process that is called master.py or client.py
	ps aux | grep 'master.py\|client.py' | grep -v grep | awk '{print $$2}' | xargs kill -9 || true