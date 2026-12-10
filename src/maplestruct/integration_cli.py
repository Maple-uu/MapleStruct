"""Public CLI for the design integration file contracts."""
import json
from pathlib import Path

from . import application, integration, session


def register(sub):
    ops = sub.add_parser("integrate", help="review and apply a scoped design to an existing application")
    commands = ops.add_subparsers(dest="stage", required=True)
    for name, fields in {
        "analyze":["target","mapping"], "plan":["target","mapping","session","package","case","work"],
        "preview":["work","destination"], "review":["work","before","after"], "approve":["work"],
        "reject":["work"], "apply":["work"], "record":["work","results"], "rollback":["work"],
        "restore-fixture":["case"]
    }.items():
        p = commands.add_parser(name)
        for field in fields:
            p.add_argument(field,type=str if field == "case" else Path)
        if name == "approve":
            p.add_argument("--synthetic", action="store_true", help="order desk fixture only; never confirms design preferences")


def run(args):
    try:
        if args.stage == "analyze":
            result = integration.analyze(args.target,args.mapping)
        elif args.stage == "plan":
            result = integration.plan(args.target,args.mapping,args.session,args.package,args.case,args.work)
        elif args.stage == "preview":
            result = application.preview(args.work,args.destination)
        elif args.stage == "review":
            result = application.review(args.work,args.before,args.after)
        elif args.stage == "approve":
            result = application.approve(args.work,args.synthetic)
        elif args.stage == "restore-fixture":
            result = application.restore_fixture(args.case)
        elif args.stage == "record":
            result = application.record(args.work,args.results)
            if result["status"] == "rolled-back":
                print(json.dumps(result))
                return 2
        else:
            result = getattr(application,args.stage)(args.work)
    except session.LockConflict as err:
        print(json.dumps({"conflicts":err.conflicts}, ensure_ascii=False))
        return 4
    except (ValueError,OSError,KeyError,TypeError,session.SessionError) as err:
        print(json.dumps({"refused":str(err)}, ensure_ascii=False))
        return 2
    print(json.dumps(result, indent=2,ensure_ascii=False))
    return 0
