// SPDX-License-Identifier: MIT
pragma solidity 0.8.11;

/// Original course contracts. Operation IDs fence uncertain retries across process restarts.
abstract contract OperationLedger {
    struct Operation { bytes32 payload; address actor; uint256 blockNumber; }
    mapping(bytes32 => Operation) public operations;
    event OperationApplied(bytes32 indexed id, bytes32 payload, address actor);
    modifier once(bytes32 id) {
        require(id != bytes32(0), "EMPTY_OPERATION");
        bytes32 payload = keccak256(abi.encodePacked(msg.sig, msg.data[36:]));
        Operation memory previous = operations[id];
        if (previous.actor != address(0)) {
            require(previous.actor == msg.sender && previous.payload == payload, "OPERATION_CONFLICT");
        } else {
            operations[id] = Operation(payload, msg.sender, block.number);
            _;
            emit OperationApplied(id, payload, msg.sender);
        }
    }
}

library Signature {
    uint256 constant HALF_N=0x7fffffffffffffffffffffffffffffff5d576e7357a4501ddfe92f46681b20a0;
    function valid(bytes32 digest, bytes memory sig, address signer) internal pure returns(bool) {
        if(sig.length!=65 || signer==address(0)) return false;
        bytes32 r; bytes32 s; uint8 v;
        assembly { r:=mload(add(sig,32)) s:=mload(add(sig,64)) v:=byte(0,mload(add(sig,96))) }
        if(v<27) v+=27;
        return (v==27||v==28) && uint256(s)>0 && uint256(s)<=HALF_N && ecrecover(digest,v,r,s)==signer;
    }
}

contract OrganizationRegistry is OperationLedger {
    address public immutable administrator;
    mapping(address=>uint256) public organization;
    mapping(address=>uint8) public role;
    event MemberChanged(address indexed account,uint256 organization,uint8 role);
    constructor(){administrator=msg.sender;organization[msg.sender]=1;role[msg.sender]=1;}
    function setMember(bytes32 op,address account,uint256 org,uint8 value) external once(op) {
        require(msg.sender==administrator,"ADMIN_ONLY");
        require(account!=address(0)&&account!=administrator&&org>0&&value<=4,"INVALID_MEMBER");
        organization[account]=org;role[account]=value;emit MemberChanged(account,org,value);
    }
}

contract SoftwareIdentityRegistry is OperationLedger {
    struct Identity {address controller;uint256 org;bytes32 document;uint256 revision;bool active;address assertionKey;uint256 keyRevision;}
    OrganizationRegistry public immutable members;
    bytes32 public immutable networkDomain;
    mapping(bytes32=>Identity) private records;
    mapping(bytes32=>mapping(uint256=>bytes32)) public documents;
    mapping(bytes32=>mapping(uint256=>address)) public keys;
    event IdentityChanged(bytes32 indexed id,uint256 revision,bytes32 document,address key,uint256 keyRevision,bool active);
    constructor(address m,bytes32 network){members=OrganizationRegistry(m);networkDomain=network;}
    function create(bytes32 op,bytes32 id,bytes32 document,address key) external once(op) {
        require(records[id].controller==address(0)&&id!=bytes32(0)&&document!=bytes32(0)&&key!=address(0),"DUPLICATE_OR_EMPTY");
        require(members.role(msg.sender)==1||members.role(msg.sender)==2,"PUBLISHER_ONLY");
        records[id]=Identity(msg.sender,members.organization(msg.sender),document,1,true,key,1);
        documents[id][1]=document;keys[id][1]=key;emit IdentityChanged(id,1,document,key,1,true);
    }
    function update(bytes32 op,bytes32 id,uint256 expected,bytes32 document) external once(op) {
        Identity storage d=records[id];_owner(d,expected);require(document!=bytes32(0),"EMPTY_DOCUMENT");
        d.document=document;d.revision++;documents[id][d.revision]=document;
        emit IdentityChanged(id,d.revision,document,d.assertionKey,d.keyRevision,true);
    }
    function rotationIntent(bytes32 id,uint256 expected,address next,bytes32 document,uint256 deadline) public view returns(bytes32){
        return keccak256(abi.encode(networkDomain,address(this),id,expected,next,document,deadline));
    }
    function rotate(bytes32 op,bytes32 id,uint256 expected,address next,bytes32 document,uint256 deadline,bytes memory oldProof,bytes memory newProof) external once(op) {
        Identity storage d=records[id];_owner(d,expected);
        require(next!=address(0)&&next!=d.assertionKey&&document!=bytes32(0)&&block.timestamp<=deadline,"INVALID_ROTATION");
        bytes32 digest=rotationIntent(id,expected,next,document,deadline);
        require(Signature.valid(digest,oldProof,d.assertionKey)&&Signature.valid(digest,newProof,next),"KEY_PROOF_REQUIRED");
        d.assertionKey=next;d.keyRevision++;d.revision++;d.document=document;
        documents[id][d.revision]=document;keys[id][d.keyRevision]=next;
        emit IdentityChanged(id,d.revision,document,next,d.keyRevision,true);
    }
    function deactivate(bytes32 op,bytes32 id,uint256 expected) external once(op){
        Identity storage d=records[id];_owner(d,expected);d.active=false;d.revision++;documents[id][d.revision]=d.document;
        emit IdentityChanged(id,d.revision,d.document,d.assertionKey,d.keyRevision,false);
    }
    function _owner(Identity storage d,uint256 expected) private view {require(d.active&&d.controller==msg.sender&&d.revision==expected,"IDENTITY_CONFLICT");require(members.role(msg.sender)==1||members.role(msg.sender)==2,"PUBLISHER_ONLY");}
    function current(bytes32 id) external view returns(address,uint256,bool,uint256,bytes32,address,uint256){Identity memory d=records[id];return(d.controller,d.org,d.active,d.revision,d.document,d.assertionKey,d.keyRevision);}
    function clockNow() external view returns(uint256){return block.timestamp;}
}

contract ScanEvidenceRegistry is OperationLedger {
    struct Evidence {bytes32 software;bytes32 version;bytes32 artifact;bytes32 sbom;bytes32 report;bytes32 snapshot;address publisher;uint256 org;uint8 status;address reviewer;}
    OrganizationRegistry public immutable members;SoftwareIdentityRegistry public immutable identities;
    mapping(bytes32=>Evidence) private records;
    event EvidenceRecorded(bytes32 indexed id,bytes32 indexed software,bytes32 artifact,bytes32 sbom,bytes32 report,bytes32 snapshot);
    event EvidenceReviewed(bytes32 indexed id,address reviewer,uint8 status);
    constructor(address m,address d){members=OrganizationRegistry(m);identities=SoftwareIdentityRegistry(d);}
    function record(bytes32 op,bytes32 id,bytes32 sw,bytes32 version,bytes32 artifact,bytes32 sbom,bytes32 report,bytes32 snapshot) external once(op){
        (address controller,uint256 org,bool active,,,,)=identities.current(sw);
        require(active&&controller==msg.sender,"CONTROLLER_ONLY");
        require(records[id].publisher==address(0)&&artifact!=bytes32(0)&&sbom!=bytes32(0)&&report!=bytes32(0)&&snapshot!=bytes32(0),"DUPLICATE_OR_EMPTY");
        records[id]=Evidence(sw,version,artifact,sbom,report,snapshot,msg.sender,org,1,address(0));
        emit EvidenceRecorded(id,sw,artifact,sbom,report,snapshot);
    }
    function review(bytes32 op,bytes32 id,bool approved) external once(op){
        Evidence storage e=records[id];uint8 r=members.role(msg.sender);
        require(e.status==1&&(r==1||r==3)&&members.organization(msg.sender)==e.org&&msg.sender!=e.publisher,"INDEPENDENT_REVIEW_REQUIRED");
        e.status=approved?2:3;e.reviewer=msg.sender;emit EvidenceReviewed(id,msg.sender,e.status);
    }
    function binding(bytes32 id) external view returns(bytes32,bytes32,bytes32,bytes32,bytes32,address,uint8){Evidence memory e=records[id];return(e.software,e.version,e.artifact,e.sbom,e.report,e.publisher,e.status);}
}

contract SoftwareReleaseRegistry is OperationLedger {
    struct Release {bytes32 software;bytes32 evidence;bytes32 artifact;address signer;bytes32 intent;bool revoked;uint256 keyRevision;uint256 identityRevision;}
    SoftwareIdentityRegistry public immutable identities;ScanEvidenceRegistry public immutable evidence;bytes32 public immutable networkDomain;
    mapping(bytes32=>Release) public releases;mapping(address=>uint256) public nonces;
    event Published(bytes32 indexed key,bytes32 indexed software,bytes32 artifact,address signer);
    event Revoked(bytes32 indexed key,bytes32 reason);
    constructor(address d,address e,bytes32 network){identities=SoftwareIdentityRegistry(d);evidence=ScanEvidenceRegistry(e);networkDomain=network;}
    function intent(bytes32 sw,bytes32 version,bytes32 proof,uint256 nonce,uint256 deadline) public view returns(bytes32){return keccak256(abi.encode(networkDomain,address(this),sw,version,proof,nonce,deadline));}
    function publish(bytes32 op,bytes32 sw,bytes32 version,bytes32 proof,uint256 nonce,uint256 deadline,bytes memory signature) external once(op){
        (address controller,,bool active,uint256 revision,,address key,uint256 keyRevision)=identities.current(sw);
        require(active&&controller==msg.sender,"CONTROLLER_ONLY");
        require(nonces[controller]==nonce&&block.timestamp<=deadline,"EXPIRED_OR_REPLAY");
        bytes32 digest=intent(sw,version,proof,nonce,deadline);
        require(Signature.valid(digest,signature,key),"INVALID_SIGNATURE");
        _publish(sw,version,proof,key,digest,keyRevision,revision);nonces[controller]++;
    }
    function _publish(bytes32 sw,bytes32 version,bytes32 proof,address signer,bytes32 digest,uint256 keyRevision,uint256 revision) private {
        (bytes32 s,bytes32 v,bytes32 artifact,,,address publisher,uint8 status)=evidence.binding(proof);
        require(s==sw&&v==version&&publisher==msg.sender&&status==2,"UNAPPROVED_OR_MISMATCHED");
        bytes32 key=keyOf(sw,version);require(releases[key].signer==address(0),"IMMUTABLE_VERSION");
        releases[key]=Release(sw,proof,artifact,signer,digest,false,keyRevision,revision);emit Published(key,sw,artifact,signer);
    }
    function revoke(bytes32 op,bytes32 key,bytes32 reason) external once(op){
        Release storage r=releases[key];(address controller,,,,,,)=identities.current(r.software);
        require(r.signer!=address(0)&&!r.revoked&&msg.sender==controller&&reason!=bytes32(0),"INVALID_REVOCATION");
        r.revoked=true;emit Revoked(key,reason);
    }
    function keyOf(bytes32 sw,bytes32 version) public pure returns(bytes32){return keccak256(abi.encode(sw,version));}
}
