import sys
import json
from collections import defaultdict


class NetworkSimulator:
    def __init__(self, data):
        self.nodes = data.get("end-points", []) + data.get("switches", [])
        self.links = {}
        for link in data.get("links", []):
            eps = link.get("points")
            if not eps or len(eps) != 2:
                raise ValueError(f"Each link must have two endpoints, got: {eps}")
            a, b = eps
            cap = float(link.get("capacity", 0))
            key = frozenset((a, b))
            self.links[key] = {"capacity": cap, "residual": cap}

        # adjacency for possible path validation (not heavily used here)
        self.adj = defaultdict(list)
        for key in self.links:
            a, b = tuple(key)
            self.adj[a].append(b)
            self.adj[b].append(a)

        self.possible_circuits = data.get("possible-circuits", [])
        self.demands = []
        for i, d in enumerate(data.get("simulation", {}).get("demands", [])):
            src, dst = d["end-points"]
            bw = float(d["demand"])
            start = int(d["start-time"])
            end = int(d["end-time"])
            self.demands.append({
                "id": f"d{i+1}",
                "src": src,
                "dst": dst,
                "bandwidth": bw,
                "start": start,
                "end": end,
                "allocated": False,
                "path": None
            })

    def allocate(self, demand):
        for circuit in self.possible_circuits:
            if circuit[0] != demand["src"] or circuit[-1] != demand["dst"]:
                continue
            enough = True
            for i in range(len(circuit) - 1):
                key = frozenset((circuit[i], circuit[i+1]))
                if self.links[key]["residual"] < demand["bandwidth"]:
                    enough = False
                    break
            if enough:
                for i in range(len(circuit) - 1):
                    key = frozenset((circuit[i], circuit[i+1]))
                    self.links[key]["residual"] -= demand["bandwidth"]
                demand["allocated"] = True
                demand["path"] = circuit
                return True, circuit
        return False, None

    def deallocate(self, demand):
        if not demand["allocated"] or not demand["path"]:
            return False
        for i in range(len(demand["path"]) - 1):
            key = frozenset((demand["path"][i], demand["path"][i+1]))
            self.links[key]["residual"] += demand["bandwidth"]
            if self.links[key]["residual"] > self.links[key]["capacity"]:
                self.links[key]["residual"] = self.links[key]["capacity"]
        demand["allocated"] = False
        demand["path"] = None
        return True

    def simulate(self):
        events = []
        for idx, d in enumerate(self.demands):
            events.append((d["start"], 1, "alloc", idx))
            events.append((d["end"], 0, "dealloc", idx))
        # sort: by time, then alloc before dealloc, then demand index
        events.sort(key=lambda x: (x[0], -x[1], x[3]))

        output_lines = []
        ev_no = 1
        for time, _, etype, didx in events:
            d = self.demands[didx]
            if etype == "alloc":
                success, _ = self.allocate(d)
                status = "successful" if success else "unsuccessful"
                line = f"{ev_no}. demand allocation: {d['src']}<->{d['dst']} st:{time} – {status}"
                output_lines.append(line)
                ev_no += 1
            else:  # dealloc
                if d["allocated"]:  # ✅ only deallocate if it was really allocated
                    self.deallocate(d)
                    line = f"{ev_no}. demand deallocation: {d['src']}<->{d['dst']} st:{time}"
                    output_lines.append(line)
                    ev_no += 1
        return output_lines


def main():
    if len(sys.argv) != 2:
        print("Usage: python client.py cs.json")
        sys.exit(1)
    fname = sys.argv[1]
    try:
        with open(fname, 'r') as f:
            data = json.load(f)
    except Exception as e:
        print(f"Error reading JSON file: {e}")
        sys.exit(2)

    sim = NetworkSimulator(data)
    lines = sim.simulate()
    for l in lines:
        print(l)


if __name__ == "__main__":
    main()
