fn main() {
    let args: Vec<String> = std::env::args().skip(1).collect();
    let code = qsp::cli::main_with_args(&args);
    std::process::exit(code);
}
