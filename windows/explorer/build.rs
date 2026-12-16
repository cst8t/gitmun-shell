fn main() {
    println!("cargo:rerun-if-changed=icons");
    println!("cargo:rerun-if-changed=icons.rc");
    embed_resource::compile("icons.rc", embed_resource::NONE)
        .manifest_required()
        .unwrap();
}
