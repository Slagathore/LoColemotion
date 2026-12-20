"""Mutual start check for the synthetic compiler child, under its existing job.

A launcher can have additional processes between the wrapper and Python.
The owner holds the live process handles through attestation. It must
witness the actual child and its parent chain inside this exact job.
No process names, paths or identities outside that job are retained.
"""
import ctypes as C
from ctypes import wintypes as W
import json
import os
from pathlib import Path
import time

from contained_stage_owner_v2 import OwnedChild,jobs

ROOT=Path(__file__).resolve().parents[2]


def require(test,message):
    if not test:
        raise ValueError(message)


def read(path):
    return json.loads(path.read_bytes())


def publish(path,x):
    draft=path.with_suffix(".draft")
    with draft.open("xb") as f:
        f.write((json.dumps(x,allow_nan=False,indent=2)+"\n").encode())
    draft.rename(path)


class ProcessEntry(C.Structure):
    # Match the platform's pointer width. Only inspect IDs from our job.
    _fields_=[("size",W.DWORD),("usage",W.DWORD),("pid",W.DWORD),("heap",C.c_size_t),
              ("module",W.DWORD),("threads",W.DWORD),("parent",W.DWORD),
              ("priority",W.LONG),("flags",W.DWORD),("image",W.WCHAR*260)]


def parents(ids):
    snapshot=jobs.api("CreateToolhelp32Snapshot",[W.DWORD,W.DWORD],W.HANDLE)(2,0)
    require(snapshot and snapshot!=C.c_void_p(-1).value,"No process table")
    try:
        first=jobs.api("Process32FirstW",[W.HANDLE,C.POINTER(ProcessEntry)])
        advance=jobs.api("Process32NextW",[W.HANDLE,C.POINTER(ProcessEntry)])
        row=ProcessEntry()
        row.size=C.sizeof(row)
        jobs.checked(first(snapshot,C.byref(row)))
        result={}
        while True:
            if row.pid in ids:
                result[row.pid]=row.parent
                if result.keys()==ids:
                    return result
            if not advance(snapshot,C.byref(row)):
                raise ValueError("Incomplete process witness")
    finally:
        jobs.close(snapshot)


def check_chain(request,members,wrapper):
    """Reject stale handles, missing parents, cycles and crossed permits."""
    require(type(wrapper) is int and wrapper>0 and request["permit"]==wrapper and
            type(request["pid"]) is int and request["pid"]>0 and request["pid"]!=wrapper
            and type(request["parent"]) is int and request["parent"]>0,"Crossed launch request")
    lookup={}
    for m in members:
        pid=m["pid"]
        require(type(pid) is int and pid>0 and pid not in lookup and m["exact_member"] is True
                and type(m["creation_filetime"]) is int and m["creation_filetime"]>0
                and type(m["parent"]) is int,"Invalid job witness")
        lookup[pid]=m
    pid=request["pid"]
    require(pid in lookup and lookup[pid]["parent"]==request["parent"] and
            lookup[pid]["creation_filetime"]==request["creation_filetime"],"Leaf identity changed")
    chain=[]
    while True:
        require(pid not in chain and pid in lookup,"Incomplete process lineage")
        chain.append(pid)
        child=lookup[pid]
        if pid==wrapper:
            break
        pid=child["parent"]
        require(pid in lookup and lookup[pid]["creation_filetime"]<=child["creation_filetime"],
                "Replaced or missing parent")
    return chain


def current(folder,role,plan):
    require(folder.is_absolute() and (folder/"contained.permit").is_file() and jobs.current_in_job(),
            "No compiler job or launch permit")
    token=int((folder/"contained.permit").read_text(encoding="ascii"))
    return dict(jobs.current_identity(),parent=os.getppid(),permit=token,role=role,plan=plan)


def await_attestation(folder,role,plan):
    request=current(folder,role,plan)
    publish(folder/"request.json",request)
    end=time.monotonic()+60
    while not (folder/"attestation.json").exists():
        require(time.monotonic()<end,"Compiler attestation timeout")
        time.sleep(.02)
    reply=read(folder/"attestation.json")
    require(reply["request"]==request==current(folder,role,plan)
            and reply["path"]==check_chain(request,reply["members"],request["permit"]),
            "Wrong compiler attestation")
    for m in reply["members"]:
        if m["pid"] in reply["path"]:
            require(jobs.alive(m),"Expired compiler witness")
    return reply


def identity(handle,pid,parent):
    start,stop,kernel,user=(W.FILETIME() for _ in range(4))
    jobs.checked(jobs.times(handle,C.byref(start),C.byref(stop),C.byref(kernel),C.byref(user)))
    return dict(pid=pid,parent=parent,creation_filetime=(start.dwHighDateTime<<32)|start.dwLowDateTime,
                exact_member=True)


def attest(child,folder,role,plan):
    request=read(folder/"request.json")
    require(request["role"]==role and request["plan"]==plan and
            child.process.pid==int((folder/"contained.permit").read_text(encoding="ascii")),
            "Permit or role mismatch")
    ids=set(child.job.pids())
    handles={}
    try:
        for pid in ids:
            handle=jobs.checked(jobs.open_process(0x1000|0x100000,False,pid))
            handles[pid]=handle
            exact=W.BOOL()
            jobs.checked(jobs.in_job(handle,child.job.handle,C.byref(exact)))
            require(exact.value,"Witness outside owned job")
        links=parents(ids)
        members=[identity(handles[p],p,links[p]) for p in sorted(ids)]
        chain=check_chain(request,members,child.process.pid)
        require(set(child.job.pids())==ids and all(jobs.wait(h,0)==258 for h in handles.values()),
                "Job changed before approval")
        publish(folder/"attestation.json",dict(request=request,members=members,path=chain))
    finally:
        for handle in handles.values():
            jobs.close(handle)


def run_child(command,folder,timeout,env,role,plan):
    from run_contact_sequence_native_v2 import validate_cleanup
    require(folder.is_absolute() and not folder.exists(),"Fresh absolute compiler stage")
    folder.mkdir()
    child=OwnedChild(command,ROOT,dict(PYTHONDONTWRITEBYTECODE="1",**env),folder)
    start=time.monotonic()
    try:
        while not (folder/"request.json").exists():
            require(child.process.poll() is None and time.monotonic()-start<min(timeout,60),
                    "No live compiler request")
            time.sleep(.02)
        attest(child,folder,role,plan)
        while child.process.poll() is None:
            require(time.monotonic()-start<timeout,"Compiler child time bound")
            time.sleep(.05)
        require(child.process.returncode==0,"Compiler leaf failure")
    finally:
        child.close()
    validate_cleanup(read(folder/"cleanup.json"))
