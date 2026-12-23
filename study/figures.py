from pathlib import Path
import sys
import csv
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np

out = Path(sys.argv[1] if len(sys.argv)>1 else "expanded")
plt.rcParams.update({"font.size":9,"axes.spines.top":False,"axes.spines.right":False,
                     "axes.spines.left":False,"axes.edgecolor":"#ABB7C3","axes.axisbelow":True,
                     "svg.fonttype":"path","svg.hashsalt":"fine"})
ink, green, red, blue = "#203749","#00836E","#BF552A","#4169AA"

with (out/"summary.csv").open() as f:
    records = {(r["corpus"],r["split"],r["method"]):r for r in csv.DictReader(f)}
methods = ["min4","half","adaptive","point10","point12","zeros"]
fig, axs = plt.subplots(1,2,figsize=(7.1,2.8), layout="constrained")
for ax, corpus, name in zip(axs, ["MB","eth"],["a   Middlebury","b   ETH3D"]):
    for i, (split,label,colour) in enumerate([("near","Near",green),("far","Independent",blue)]):
        d = [records[corpus,split,m] for m in methods]
        v,l,h = [np.array([float(r[k]) for r in d]) for k in ("family_mean","lo","hi")]
        ax.errorbar(v,np.arange(len(d))+.23*i,xerr=[v-l,h-v],fmt="o",markersize=4,
                    capsize=2,lw=1,label=label,color=colour)
    ax.set_yticks(np.arange(len(d))+.115, methods if corpus=="MB" else [""]*len(d))
    ax.set(xlim=(0,.31),xticks=[0,.1,.2,.3],xlabel="Fine tiles read per query")
    ax.invert_yaxis()
    ax.tick_params(axis="y",length=0)
    ax.set_title(name,loc="left",color=ink,fontweight="bold",fontsize=10)
    ax.grid(axis="x",alpha=.3)
axs[1].legend(frameon=False,fontsize=8,loc="lower right")
fig.savefig(out/"reads.svg",metadata={"Date":None})

with (out/"physical.csv").open() as f:
    d = {(r["layout"],r["method"]):r for r in csv.DictReader(f)}
fig, axs = plt.subplots(1,2,figsize=(7.1,2.8),layout="constrained")
for ax, k, title in zip(axs, ["cluster","uniform"],["a   Clustered goals", "b   Dispersed goals"]):
    choices = ["forget","summary","known","uniform","full"]
    s,h = [np.array([int(d[k,m][key]) for m in choices]) for key in ("success","hits")]
    y = np.arange(len(s))
    ax.barh(y,512,color="#E5EBEE",height=.63)
    ax.barh(y,s,color=[blue,green,blue,blue,ink],height=.63)
    ax.barh(y,h,left=s,color=red,height=.63)
    for i,x in enumerate(s):
        ax.text(x-8,i,str(x),va="center",ha="right",color="white",fontsize=8)
    ax.set_yticks(y,["Forget","Summary","Full cache","Uniform","Uncapped"] if k=="cluster" else [""]*len(y))
    ax.tick_params(axis="y",length=0)
    ax.invert_yaxis()
    ax.set(xlim=(0,512),xticks=[0,128,256,384,512],xlabel="Decisions")
    ax.set_title(title,loc="left",color=ink,fontweight="bold",fontsize=10)
fig.savefig(out/"boards.svg",metadata={"Date":None})
