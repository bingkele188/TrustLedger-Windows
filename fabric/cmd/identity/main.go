package main

import (
	"crypto/sha256"
	"encoding/hex"
	"encoding/json"
	"fmt"
	secp "github.com/decred/dcrd/dcrec/secp256k1/v4"
	"github.com/decred/dcrd/dcrec/secp256k1/v4/ecdsa"
	"github.com/hyperledger/fabric-chaincode-go/v2/pkg/cid"
	"github.com/hyperledger/fabric-chaincode-go/v2/shim"
	pb "github.com/hyperledger/fabric-protos-go-apiv2/peer"
	"golang.org/x/crypto/sha3"
	"math/big"
	"os"
	"strconv"
	"strings"
)

type Ledger struct{}
type Record struct {
	Controller      string            `json:"controller"`
	Org             uint64            `json:"org"`
	Active          bool              `json:"active"`
	Revision        uint64            `json:"revision"`
	Document        string            `json:"document"`
	Key             string            `json:"key"`
	KeyRevision     uint64            `json:"keyRevision"`
	Documents       map[string]string `json:"documents"`
	Keys            map[string]string `json:"keys"`
	Legacy          bool              `json:"legacy"`
	LastTransaction string            `json:"lastTransactionId"`
}
type Command struct {
	Method string   `json:"method"`
	Args   []string `json:"args"`
	Org    uint64   `json:"org"`
}
type Operation struct {
	Actor  string `json:"actor"`
	Digest string `json:"digest"`
	Tx     string `json:"transactionId"`
}
type Configuration struct {
	Network string `json:"network"`
	Mirror  string `json:"mirror"`
}
type Imported struct {
	ID     string `json:"id"`
	Record Record `json:"record"`
}

func (l *Ledger) Init(s shim.ChaincodeStubInterface) *pb.Response { return shim.Success(nil) }
func fail(e error) *pb.Response                                   { return shim.Error(e.Error()) }
func ok(v any) *pb.Response {
	b, e := json.Marshal(v)
	if e != nil {
		return fail(e)
	}
	return shim.Success(b)
}
func read(s shim.ChaincodeStubInterface, k string, v any) error {
	b, e := s.GetState(k)
	if e != nil {
		return e
	}
	if b == nil {
		return fmt.Errorf("not found")
	}
	return json.Unmarshal(b, v)
}
func put(s shim.ChaincodeStubInterface, k string, v any) error {
	b, e := json.Marshal(v)
	if e != nil {
		return e
	}
	return s.PutState(k, b)
}
func require(b bool, m string) error {
	if !b {
		return fmt.Errorf("%s", m)
	}
	return nil
}
func validHex(v string, n int) bool {
	b, e := hex.DecodeString(strings.TrimPrefix(v, "0x"))
	return e == nil && len(b) == n && new(big.Int).SetBytes(b).Sign() != 0
}
func actor(s shim.ChaincodeStubInterface) (string, bool, error) {
	c, e := cid.GetX509Certificate(s)
	if e != nil {
		return "", false, e
	}
	m, e := cid.GetMSPID(s)
	if e != nil || m != "Org1MSP" {
		return "", false, fmt.Errorf("authorized issuer MSP required")
	}
	admin := false
	for _, o := range c.Subject.OrganizationalUnit {
		if o == "admin" {
			admin = true
		}
	}
	return strings.ToLower(c.Subject.CommonName), admin, nil
}
func (l *Ledger) Invoke(s shim.ChaincodeStubInterface) *pb.Response {
	f, a := s.GetFunctionAndParameters()
	if len(a) != 1 {
		return fail(fmt.Errorf("one JSON argument required"))
	}
	who, admin, e := actor(s)
	if e != nil {
		return fail(e)
	}
	switch f {
	case "Configuration":
		var c Configuration
		if read(s, "configuration", &c) != nil { return ok(nil) }; return ok(c)
	case "Configure":
		if !admin {
			return fail(fmt.Errorf("admin required"))
		}
		var c Configuration
		if e = json.Unmarshal([]byte(a[0]), &c); e != nil {
			return fail(e)
		}
		if !validHex(c.Network, 32) || !validHex(c.Mirror, 20) {
			return fail(fmt.Errorf("invalid network binding"))
		}
		var old Configuration
		if read(s, "configuration", &old) == nil {
			if old != c {
				return fail(fmt.Errorf("network binding cannot change"))
			}
			return ok(old)
		}
		if e = put(s, "configuration", c); e != nil {
			return fail(e)
		}
		return ok(c)
	case "ReadMany":
		var ids []string
		if e = json.Unmarshal([]byte(a[0]), &ids); e != nil {
			return fail(e)
		}
		if len(ids) > 5000 {
			return fail(fmt.Errorf("read batch limit"))
		}
		out := map[string]any{}
		for _, id := range ids {
			var r Record
			if read(s, "id/"+id, &r) == nil {
				out[id] = r
			}
		}
		return ok(out)
	case "Read":
		var r Record
		if read(s, "id/"+a[0], &r) != nil {
			return ok(nil)
		}
		return ok(r)
	case "Operation":
		var o Operation
		if read(s, "op/"+a[0], &o) != nil {
			return ok(nil)
		}
		return ok(o)
	case "Import":
		if !admin {
			return fail(fmt.Errorf("admin required"))
		}
		var items []Imported
		if e = json.Unmarshal([]byte(a[0]), &items); e != nil {
			return fail(e)
		}
		if len(items) > 50 {
			return fail(fmt.Errorf("batch limit"))
		}
		for _, v := range items {
			if !validHex(v.ID, 32) || !validHex(v.Record.Document, 32) || v.Record.Revision == 0 || !validHex(v.Record.Controller, 20) {
				return fail(fmt.Errorf("invalid legacy identity"))
			}
			var old Record
			if read(s, "id/"+v.ID, &old) == nil {
				ob, _ := json.Marshal(old)
				v.Record.Legacy = true
				v.Record.LastTransaction = old.LastTransaction
				nb, _ := json.Marshal(v.Record)
				if string(ob) != string(nb) {
					return fail(fmt.Errorf("cannot overwrite an identity with an import"))
				}
				continue
			}
			v.Record.Legacy = true
			v.Record.LastTransaction = s.GetTxID()
			if e = put(s, "id/"+v.ID, v.Record); e != nil {
				return fail(e)
			}
		}
		return ok(map[string]any{"imported": len(items), "transactionId": s.GetTxID()})
	case "Apply":
		if !validHex(who, 20) {
			return fail(fmt.Errorf("per-user client certificate required"))
		}
		var c Command
		if e = json.Unmarshal([]byte(a[0]), &c); e != nil {
			return fail(e)
		}
		if len(c.Args) < 2 {
			return fail(fmt.Errorf("missing arguments"))
		}
		for _, x := range c.Args {
			if len(x) < 2 || x[1] != ':' {
				return fail(fmt.Errorf("typed arguments required"))
			}
		}
		args := make([]string, len(c.Args))
		for i, x := range c.Args {
			args[i] = strings.TrimPrefix(x[2:], "0x")
		}
		op, id := args[0], args[1]
		if !validHex(op, 32) || !validHex(id, 32) {
			return fail(fmt.Errorf("invalid identifiers"))
		}
		digest := fmt.Sprintf("%x", sha256.Sum256([]byte(c.Method+"\n"+strings.Join(c.Args[1:], "\n"))))
		var previous Operation
		if read(s, "op/"+op, &previous) == nil {
			if previous.Actor != who || previous.Digest != digest {
				return fail(fmt.Errorf("operation actor or payload conflict"))
			}
			return ok(previous)
		}
		var r Record
		exists := read(s, "id/"+id, &r) == nil
		if c.Method == "create" {
			if exists || len(args) != 4 || !validHex(args[2], 32) || !validHex(args[3], 20) || c.Org == 0 {
				return fail(fmt.Errorf("invalid or duplicate create"))
			}
			r = Record{Controller: who, Org: c.Org, Active: true, Revision: 1, Document: args[2], Key: "0x" + args[3], KeyRevision: 1, Documents: map[string]string{"1": args[2]}, Keys: map[string]string{"1": "0x" + args[3]}}
		} else {
			if !exists || len(args) < 3 || !r.Active || r.Controller != who {
				return fail(fmt.Errorf("identity owner or active state conflict"))
			}
			expected, err := strconv.ParseUint(args[2], 10, 64)
			if err != nil || expected != r.Revision {
				return fail(fmt.Errorf("stale identity revision"))
			}
			switch c.Method {
			case "update":
				if len(args) != 4 || !validHex(args[3], 32) {
					return fail(fmt.Errorf("invalid document"))
				}
				r.Document = args[3]
			case "rotate":
				if len(args) != 8 || !validHex(args[3], 20) || !validHex(args[4], 32) || strings.EqualFold("0x"+args[3], r.Key) {
					return fail(fmt.Errorf("invalid rotation"))
				}
				var config Configuration
				if e = read(s, "configuration", &config); e != nil {
					return fail(e)
				}
				deadline, err := strconv.ParseInt(args[5], 10, 64)
				if err != nil {
					return fail(err)
				}
				ts, err := s.GetTxTimestamp()
				if err != nil {
					return fail(err)
				}
				now := ts.Seconds
				if deadline > 1000000000000 {
					now *= 1000
				}
				if deadline < now {
					return fail(fmt.Errorf("rotation expired"))
				}
				digest, err := rotationDigest(config, id, expected, args[3], args[4], args[5])
				if err != nil {
					return fail(err)
				}
				if !validSignature(digest, args[6], r.Key) || !validSignature(digest, args[7], "0x"+args[3]) {
					return fail(fmt.Errorf("old and new key proofs required"))
				}
				r.Key = "0x" + args[3]
				r.KeyRevision++
				r.Document = args[4]
				r.Keys[strconv.FormatUint(r.KeyRevision, 10)] = r.Key
			case "deactivate":
				if len(args) != 3 {
					return fail(fmt.Errorf("invalid deactivation"))
				}
				r.Active = false
			default:
				return fail(fmt.Errorf("unsupported operation"))
			}
			r.Revision++
			r.Documents[strconv.FormatUint(r.Revision, 10)] = r.Document
		}
		r.LastTransaction = s.GetTxID()
		if e = put(s, "id/"+id, r); e != nil {
			return fail(e)
		}
		o := Operation{who, digest, s.GetTxID()}
		if e = put(s, "op/"+op, o); e != nil {
			return fail(e)
		}
		event, _ := json.Marshal(map[string]any{"id": id, "revision": r.Revision, "document": r.Document, "active": r.Active, "operation": op})
		if e = s.SetEvent("IdentityChanged", event); e != nil {
			return fail(e)
		}
		return ok(o)
	default:
		return fail(fmt.Errorf("unsupported function"))
	}
}
func rotationDigest(c Configuration, id string, rev uint64, next, doc, deadline string) ([]byte, error) {
	var abi []byte
	for _, s := range []string{c.Network, c.Mirror, id, fmt.Sprintf("%x", rev), next, doc} {
		b, e := hex.DecodeString(strings.Repeat("0", len(strings.TrimPrefix(s, "0x"))%2) + strings.TrimPrefix(s, "0x"))
		if e != nil || len(b) > 32 {
			return nil, fmt.Errorf("invalid ABI word")
		}
		abi = append(abi, append(make([]byte, 32-len(b)), b...)...)
	}
	n, ok := new(big.Int).SetString(deadline, 10)
	if !ok || n.Sign() < 0 || n.BitLen() > 256 {
		return nil, fmt.Errorf("invalid deadline")
	}
	abi = append(abi, n.FillBytes(make([]byte, 32))...)
	h := sha3.NewLegacyKeccak256()
	h.Write(abi)
	return h.Sum(nil), nil
}
func validSignature(digest []byte, sigHex, address string) bool {
	sig, e := hex.DecodeString(sigHex)
	if e != nil || len(sig) != 65 {
		return false
	}
	v := sig[64]
	if v >= 27 {
		v -= 27
	}
	if v > 1 {
		return false
	}
	s := new(big.Int).SetBytes(sig[32:64])
	half := new(big.Int).Rsh(new(big.Int).Set(secp.Params().N), 1)
	if s.Sign() == 0 || s.Cmp(half) > 0 {
		return false
	}
	compact := append([]byte{27 + v}, sig[:64]...)
	p, _, e := ecdsa.RecoverCompact(compact, digest)
	if e != nil {
		return false
	}
	h := sha3.NewLegacyKeccak256()
	h.Write(p.SerializeUncompressed()[1:])
	out := h.Sum(nil)
	return strings.EqualFold("0x"+hex.EncodeToString(out[12:]), address)
}
func main() {
	server := shim.ChaincodeServer{CCID: os.Getenv("CHAINCODE_ID"), Address: os.Getenv("CHAINCODE_ADDRESS"), CC: &Ledger{}, TLSProps: shim.TLSProperties{Disabled: true}}
	if e := server.Start(); e != nil {
		fmt.Fprintln(os.Stderr, e)
		os.Exit(1)
	}
}
