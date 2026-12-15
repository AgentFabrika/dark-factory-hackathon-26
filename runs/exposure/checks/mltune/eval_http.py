import sys, time
sys.path.insert(0, "/home/lab/work/starfield-buildathon-2026/challenges/exposure/test")
import world_1 as world

if __name__ == "__main__":
    url = sys.argv[1]
    seeds = [int(x) for x in sys.argv[2:]]
    for seed in seeds:
        t0 = time.time()
        played = world.World(world.make_quarter(seed), world.Http(url), 1)
        result = played.play()
        world.audit(played)
        print(f"url={url} seed={seed} loss={result.loss} elapsed={time.time()-t0:.1f}s")
