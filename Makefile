clients: client.py
	python3 client.py -p 5001 -i 1 &
	python3 client.py -p 5002 -i 2 & 
	python3 client.py -p 5003 -i 3;

master_file: master.py
	python3 master.py &

run:
	python3 ./client.py -p 5001 -i 1 & 
	python3 ./client.py -p 5002 -i 2 & 
	python3 ./client.py -p 5003 -i 3 &
	python3 ./master.py

run_debug:
	python3 ./client.py -p 5001 -i 1 -d & 
	python3 ./client.py -p 5002 -i 2 -d & 
	python3 ./client.py -p 5003 -i 3 -d &
	python3 ./master.py -d

die:
	# Kill any process that is called master.py or client.py
	ps aux | grep 'master.py\|client.py' | grep -v grep | awk '{print $$2}' | xargs kill -9 || true