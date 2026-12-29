apt-get update & apt-get upgrade - y
apt-get install -y python-pip python-dev build-essential

# COPY ./app/requirements.txt /app/requirements.txt

apt-get install build-essential git libfuse-dev libcurl4-openssl-dev libxml2-dev mime-support automake libtool -y
apt-get install pkg-config libssl-dev -y
git clone https://github.com/s3fs-fuse/s3fs-fuse 
cd s3fs-fuse/
./autogen.sh
./configure --prefix=/usr --with-openssl
make
sudo make install
echo "user_allow_other" > /etc/fuse.conf

echo "${S3_KEY}:${S3_SECRET}" > ~/.passwd-s3fs
chmod 600 ~/.passwd-s3fs
pip install multiqc
apt-get install sra-toolkit
apt-get install fastqc
apt get sra-toolkit

apt-get install tidy  # tidy stuff
apt-get install s3fs - y
mkdir /var/www/s3
mkdir /var/www/s3/species

s3fs omicsdb-1 /var/www/s3/species/ -o url=https://fra1.digitaloceanspaces.com -o use_cache=/tmp -o allow_other -o use_path_request_style -o uid=1000 -o gid=1000
apt install kallisto

#wget https: // github.com/pachterlab/kallisto/releases/download/v0.46.0/kallisto_linux-v0.46.0.tar.gz
#RUN tar - xvzf kallisto_linux-v0.46.0.tar.gz
#RUN cp kallisto/kallisto / usr/bin/kallisto

pip install flask gunicorn3

apt-get install liblua5.1-0 - y
apt-get install libpth20 - y
apt-get install libtre5 - y
apt-get install lua-filesystem - y
apt-get install lua-lpeg - y
apt-get install lua-md5 - y
apt-get install genometools-common
apt-get install genometools - y

apt-get install gcc
apt-get install make
apt-get install libbz2-dev
apt-get install zlib1g-dev
apt-get install libncurses5-dev
apt-get install libncursesw5-dev
apt-get install liblzma-dev
cd /usr/bin
wget https://github.com/samtools/htslib/releases/download/1.9/htslib-1.9.tar.bz2
tar -vxjf htslib-1.9.tar.bz2
cd htslib-1.9
make
export PATH="$PATH:/usr/bin/htslib-1.9"

pip install - r / app/requirements.txt
apt-get install bcrypt
apt-get install samtools - y
